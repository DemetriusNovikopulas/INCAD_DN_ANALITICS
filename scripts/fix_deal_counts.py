#!/usr/bin/env python3
"""Fix revenue in dashboard-data.js using correct business logic.

Revenue is recognized when a deal enters "Waiting money" stage.
Deals that reach "Closed Won" without passing through "Waiting money" also count.

Revenue date = earliest of (date_entered_waiting_money, date_entered_closedwon).
Fallback for deals without date_entered data: use closedate if stage is closedwon.
"""

import json
import os
from datetime import datetime, timezone, timedelta, date
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "data", "raw")
JS_PATH = os.path.join(BASE, "dashboard", "js", "dashboard-data.js")

NOW = datetime.now(timezone.utc).replace(tzinfo=None)

# "Waiting money" stage IDs per pipeline
WM_STAGE_DEFAULT = "691975359"       # CAD+Metall pipeline
WM_STAGE_CUSTOM = "2652426461"       # CAD or MetallPRO only pipeline

# "Closed Won" stage IDs per pipeline
CW_STAGES = {"closedwon", "2652426437", "2652426462"}
LOST_STAGES = {"closedlost", "2652426438", "2652426463"}


def load_json(name):
    path = os.path.join(RAW, name)
    with open(path) as f:
        data = json.load(f)
    if isinstance(data, list):
        return data
    return data.get("results", data.get("records", []))


def parse_date(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)
    except Exception:
        for fmt in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(s[:26], fmt)
            except Exception:
                continue
    return None


def load_dashboard_data():
    with open(JS_PATH) as f:
        content = f.read()
    json_str = content[content.index("{"):content.rindex("}") + 1]
    return json.loads(json_str)


def save_dashboard_data(data):
    js = "// Auto-generated — do not edit manually\n"
    js += f'// Generated: {NOW.isoformat()}+00:00\n'
    js += "const DASHBOARD_DATA = " + json.dumps(data, indent=2, ensure_ascii=False) + ";\n"
    with open(JS_PATH, "w") as f:
        f.write(js)
    print(f"Saved {JS_PATH} ({os.path.getsize(JS_PATH):,} bytes)")


def build_revenue_index():
    """Build index: deal_id -> {revenue_date, amount, owner_id, dealname, ...}
    from deals_revenue_dates.json (has WM/CW entry dates from HubSpot API)."""

    rev_deals = load_json("deals_revenue_dates.json")
    index = {}

    for d in rev_deals:
        p = d.get("properties", d)
        deal_id = d.get("id") or str(p.get("hs_object_id", ""))

        wm_date = parse_date(p.get("hs_v2_date_entered_691975359")) or \
                   parse_date(p.get("hs_v2_date_entered_2652426461"))
        cw_date = parse_date(p.get("hs_v2_date_entered_closedwon")) or \
                   parse_date(p.get("hs_v2_date_entered_2652426462"))

        rev_date = min(filter(None, [wm_date, cw_date]), default=None)
        if not rev_date:
            continue

        amount = 0.0
        try:
            amount = float(p.get("amount") or 0)
        except (ValueError, TypeError):
            pass

        index[deal_id] = {
            "revenue_date": rev_date,
            "wm_date": wm_date,
            "cw_date": cw_date,
            "amount": amount,
            "owner_id": str(p.get("hubspot_owner_id", "")),
            "dealname": p.get("dealname", "Unnamed"),
            "dealstage": p.get("dealstage", ""),
            "createdate": parse_date(p.get("createdate")),
        }

    print(f"  Revenue index: {len(index)} deals with WM/CW dates")
    return index


def build_fallback_revenue(rev_index):
    """For closedwon deals NOT in rev_index, use closedate as fallback."""
    all_deals = load_json("deals.json")
    fallback = {}

    for d in all_deals:
        p = d.get("properties", d)
        deal_id = str(p.get("hs_object_id", d.get("id", "")))

        if deal_id in rev_index:
            continue

        stage = p.get("dealstage", "")
        if stage not in CW_STAGES:
            continue

        close_dt = parse_date(p.get("closedate"))
        if not close_dt or close_dt > NOW:
            continue

        amount = 0.0
        try:
            amount = float(p.get("amount") or 0)
        except (ValueError, TypeError):
            pass

        fallback[deal_id] = {
            "revenue_date": close_dt,
            "wm_date": None,
            "cw_date": close_dt,
            "amount": amount,
            "owner_id": str(p.get("hubspot_owner_id", "")),
            "dealname": p.get("dealname", "Unnamed"),
            "dealstage": stage,
            "createdate": parse_date(p.get("createdate")),
        }

    print(f"  Fallback (closedwon without WM data): {len(fallback)} deals")
    return fallback


def fix_revenue(data):
    """Recalculate all revenue metrics using WM entry date logic."""
    rev_index = build_revenue_index()
    fallback = build_fallback_revenue(rev_index)
    all_revenue = {**rev_index, **fallback}
    owner_map = data["owner_map"]

    all_deals_raw = load_json("deals.json")

    for pk in data["periods"]:
        period = data["periods"][pk]
        start = datetime.strptime(period["start"], "%Y-%m-%d")

        total_revenue = 0.0
        won_count = 0
        cycle_days_list = []
        by_month = defaultdict(lambda: {"won": 0, "revenue": 0.0})
        owner_stats = defaultdict(lambda: {"won": 0, "revenue": 0.0, "cycle_days": []})
        owner_monthly = defaultdict(lambda: defaultdict(lambda: {"won": 0, "revenue": 0.0}))
        by_week_owner = defaultdict(lambda: defaultdict(lambda: {"revenue": 0, "won": 0}))
        won_deal_details = []

        for deal_id, info in all_revenue.items():
            rev_date = info["revenue_date"]
            if rev_date < start or rev_date > NOW:
                continue

            won_count += 1
            total_revenue += info["amount"]

            mk = rev_date.strftime("%Y-%m")
            wk = rev_date.strftime("%Y-W%W")
            oid = info["owner_id"]
            owner_name = owner_map.get(oid, f"ID:{oid}")

            create_dt = info["createdate"]
            cycle_days = (rev_date - create_dt).days if create_dt else None
            if cycle_days is not None:
                cycle_days_list.append(cycle_days)

            by_month[mk]["won"] += 1
            by_month[mk]["revenue"] += info["amount"]

            owner_stats[oid]["won"] += 1
            owner_stats[oid]["revenue"] += info["amount"]
            if cycle_days is not None:
                owner_stats[oid]["cycle_days"].append(cycle_days)

            owner_monthly[oid][mk]["won"] += 1
            owner_monthly[oid][mk]["revenue"] += info["amount"]

            by_week_owner[wk][owner_name]["won"] += 1
            by_week_owner[wk][owner_name]["revenue"] += info["amount"]

            won_deal_details.append({
                "name": info["dealname"],
                "amount": info["amount"],
                "owner": owner_name,
                "owner_id": oid,
                "close_date": rev_date.strftime("%Y-%m-%d"),
                "cycle_days": cycle_days,
                "stage": info["dealstage"],
            })

        # Lost deals — still use closedate + lost stage
        lost_count = 0
        lost_deal_details = []
        by_month_lost = defaultdict(int)

        for d in all_deals_raw:
            p = d.get("properties", d)
            stage = p.get("dealstage", "")
            if stage not in LOST_STAGES:
                continue
            close_dt = parse_date(p.get("closedate"))
            if not close_dt or close_dt < start or close_dt > NOW:
                continue
            lost_count += 1
            mk = close_dt.strftime("%Y-%m")
            by_month_lost[mk] += 1

            oid = str(p.get("hubspot_owner_id", ""))
            owner_name = owner_map.get(oid, f"ID:{oid}")
            amount = 0.0
            try:
                amount = float(p.get("amount") or 0)
            except (ValueError, TypeError):
                pass

            lost_deal_details.append({
                "name": p.get("dealname", "Unnamed"),
                "amount": amount,
                "owner": owner_name,
                "owner_id": oid,
                "close_date": p.get("closedate", "")[:10],
                "stage": stage,
                "lost_reason": p.get("closed_lost_reason", ""),
            })

            # Track lost per owner
            owner_stats[oid].setdefault("lost", 0)
            owner_stats[oid]["lost"] += 1
            owner_monthly[oid][mk].setdefault("lost", 0)
            owner_monthly[oid][mk]["lost"] += 1

            by_week_wk = close_dt.strftime("%Y-W%W")
            by_week_owner[by_week_wk][owner_name].setdefault("lost", 0)
            by_week_owner[by_week_wk][owner_name]["lost"] += 1

        old_won = period["revenue"]["won_count"]
        old_lost = period["revenue"]["lost_count"]
        old_rev = period["revenue"]["total"]

        period["revenue"]["total"] = round(total_revenue, 2)
        period["revenue"]["won_count"] = won_count
        period["revenue"]["lost_count"] = lost_count

        avg_cycle = round(sum(cycle_days_list) / max(len(cycle_days_list), 1), 1)
        avg_size = round(total_revenue / max(won_count, 1), 2)
        period["avg_days_to_close"] = avg_cycle
        period["avg_deal_size"] = avg_size

        # Fix by_month
        existing_by_month = {m["month"]: m for m in period.get("by_month", [])}
        all_months = sorted(set(list(by_month.keys()) + list(by_month_lost.keys()) +
                                [m for m in existing_by_month if parse_date(m + "-01") and parse_date(m + "-01") <= NOW]))

        new_by_month = []
        for mk in all_months:
            if parse_date(mk + "-01") and parse_date(mk + "-01") > NOW:
                continue
            entry = {
                "month": mk,
                "revenue": round(by_month[mk]["revenue"], 2),
                "won": by_month[mk]["won"],
                "lost": by_month_lost.get(mk, 0),
            }
            old = existing_by_month.get(mk, {})
            for field in ("calls", "emails_sent", "emails_received", "meetings", "demos"):
                entry[field] = old.get(field, 0)
            new_by_month.append(entry)

        period["revenue"]["by_month"] = new_by_month
        period["by_month"] = new_by_month

        # Fix by_week
        for wk_entry in period.get("by_week", []):
            week = wk_entry["week"]
            if "by_owner" in wk_entry:
                for oname, odata in wk_entry["by_owner"].items():
                    correct = by_week_owner.get(week, {}).get(oname, {})
                    odata["won"] = correct.get("won", 0)
                    odata["lost"] = correct.get("lost", 0)
                    odata["revenue"] = correct.get("revenue", 0)
            if "totals" in wk_entry:
                week_data = by_week_owner.get(week, {})
                wk_entry["totals"]["won"] = sum(v.get("won", 0) for v in week_data.values())
                wk_entry["totals"]["lost"] = sum(v.get("lost", 0) for v in week_data.values())
                wk_entry["totals"]["revenue"] = sum(v.get("revenue", 0) for v in week_data.values())

        # Fix team stats
        for tm in period.get("team", []):
            oid = tm["owner_id"]
            os_data = owner_stats.get(oid, {"won": 0, "revenue": 0.0, "cycle_days": [], "lost": 0})
            tm["deals_won"] = os_data["won"]
            tm["deals_lost"] = os_data.get("lost", 0)
            tm["revenue"] = round(os_data["revenue"], 2)
            total_tm = os_data["won"] + os_data.get("lost", 0)
            tm["win_rate"] = round(os_data["won"] / max(total_tm, 1) * 100, 1)
            if os_data["cycle_days"]:
                tm["avg_days_to_close"] = round(sum(os_data["cycle_days"]) / len(os_data["cycle_days"]), 1)
            else:
                tm["avg_days_to_close"] = 0
            tm["avg_deal_size"] = round(os_data["revenue"] / max(os_data["won"], 1), 2)

            om = owner_monthly.get(oid, {})
            for m_entry in tm.get("monthly", []):
                mk = m_entry["month"]
                if parse_date(mk + "-01") and parse_date(mk + "-01") > NOW:
                    m_entry["won"] = 0
                    m_entry["lost"] = 0
                    m_entry["revenue"] = 0.0
                else:
                    corr = om.get(mk, {})
                    m_entry["won"] = corr.get("won", 0)
                    m_entry["lost"] = corr.get("lost", 0)
                    m_entry["revenue"] = round(corr.get("revenue", 0.0), 2)

            tm_activities = tm.get("calls", 0) + tm.get("emails_sent", 0) + tm.get("meetings", 0)
            tm["activity_per_deal"] = round(tm_activities / max(total_tm, 1), 1)
            tm["revenue_per_call"] = round(os_data["revenue"] / max(tm.get("calls", 1), 1), 2)

        # Deal details
        won_deal_details.sort(key=lambda x: x["amount"], reverse=True)
        lost_deal_details.sort(key=lambda x: x["amount"], reverse=True)
        period["closed_won_deals"] = won_deal_details[:50]
        period["closed_lost_deals"] = lost_deal_details[:50]

        # Lost reasons
        reason_counts = defaultdict(int)
        for d in lost_deal_details:
            r = d.get("lost_reason", "") or "Not Specified"
            reason_counts[r] += 1
        period["lost_reasons"] = [{"reason": r, "count": c} for r, c in
                                   sorted(reason_counts.items(), key=lambda x: -x[1])]

        # Derived metrics
        total_activities = period["calls"]["total"] + period["emails"]["sent"] + period["meetings"]["total"]
        total_deals = won_count + lost_count
        open_deals = period.get("pipeline_open_deals", 0)
        period["activity_per_deal"] = round(total_activities / max(total_deals, 1), 1)
        period["revenue_per_call"] = round(total_revenue / max(period["calls"]["total"], 1), 2)
        period["lead_value"] = round(total_revenue / max(total_deals + open_deals, 1), 2)

        proposal_stages = ["Proposal Sent", "Proposal sent", "Angebot", "Angebot erstellt"]
        proposal_count = 0
        for s in period.get("pipeline", []):
            if any(ps.lower() in s["stage"].lower() for ps in proposal_stages):
                proposal_count += s["count"]
        total_past_proposal = proposal_count + won_count + lost_count
        period["proposal_to_won_rate"] = round(won_count / max(total_past_proposal, 1) * 100, 1)
        period["proposal_count"] = proposal_count

        print(f"  {pk}: won {old_won}→{won_count} ({won_count-old_won:+d}), "
              f"lost {old_lost}→{lost_count} ({lost_count-old_lost:+d}), "
              f"rev €{old_rev:,.2f}→€{total_revenue:,.2f} ({total_revenue-old_rev:+,.2f})")


def fix_unassigned_emails(data):
    """Add unassigned incoming emails to the 'received' totals."""
    emails = load_json("emails.json")

    for pk in data["periods"]:
        period = data["periods"][pk]
        start = datetime.strptime(period["start"], "%Y-%m-%d")

        unassigned_received = 0
        for e in emails:
            p = e.get("properties", e)
            oid = p.get("hubspot_owner_id")
            if oid is not None and str(oid).strip() != "":
                continue
            direction = (p.get("hs_email_direction") or "").upper()
            if direction != "INCOMING_EMAIL":
                continue
            ts = parse_date(p.get("hs_timestamp") or p.get("hs_createdate") or p.get("createdate"))
            if not ts or ts < start or ts > NOW:
                continue
            unassigned_received += 1

        old = period["emails"].get("received", 0)
        base = old - period["emails"].get("unassigned_received", 0)
        period["emails"]["received"] = base + unassigned_received
        if unassigned_received > 0:
            period["emails"]["unassigned_received"] = unassigned_received
            print(f"  {pk}: +{unassigned_received} unassigned emails (received: {base}→{base+unassigned_received})")


def fix_period_dates(data):
    """Fix period start/end dates: 1w uses ISO calendar week (Mon-Sun), all get explicit end + label."""
    today = NOW.date()
    monday = today - timedelta(days=today.weekday())  # Monday of current ISO week
    month_start = today.replace(day=1)

    corrections = {
        "1w": {
            "start": monday.isoformat(),
            "end": today.isoformat(),
            "label": f"This Week ({monday.strftime('%b %d')} – {today.strftime('%b %d')})",
        },
        "1m": {
            "start": month_start.isoformat(),
            "end": today.isoformat(),
            "label": f"This Month ({month_start.strftime('%b %d')} – {today.strftime('%b %d')})",
        },
    }

    from dateutil.relativedelta import relativedelta
    m3_start = (month_start - relativedelta(months=2))
    corrections["3m"] = {
        "start": m3_start.isoformat(),
        "end": today.isoformat(),
        "label": f"Last 3 Mo ({m3_start.strftime('%b %d, %Y')} – {today.strftime('%b %d')})",
    }
    all_start = date(2024, 7, 15)
    corrections["all"] = {
        "start": all_start.isoformat(),
        "end": today.isoformat(),
        "label": f"All Data ({all_start.strftime('%b %d, %Y')} – {today.strftime('%b %d')})",
    }

    for pk, updates in corrections.items():
        if pk in data["periods"]:
            old_start = data["periods"][pk]["start"]
            data["periods"][pk]["start"] = updates["start"]
            data["periods"][pk]["end"] = updates["end"]
            data["periods"][pk]["label"] = updates["label"]
            if old_start != updates["start"]:
                print(f"  {pk}: start {old_start} → {updates['start']}")
            else:
                print(f"  {pk}: start unchanged ({old_start}), added end={updates['end']}")


def main():
    print("Loading dashboard data...")
    data = load_dashboard_data()

    print("\n=== Fixing period dates (ISO week, explicit ranges) ===")
    fix_period_dates(data)

    print("\n=== Fixing revenue (WM entry date logic) ===")
    fix_revenue(data)

    print("\n=== Fixing unassigned emails ===")
    fix_unassigned_emails(data)

    print("\nSaving corrected data...")
    save_dashboard_data(data)
    print("Done!")


if __name__ == "__main__":
    main()
