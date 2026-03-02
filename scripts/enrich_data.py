#!/usr/bin/env python3
"""Enrich dashboard-data.js with additional metrics computed from raw HubSpot data."""

import json
import os
from datetime import datetime, timedelta
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "data", "raw")
JS_PATH = os.path.join(BASE, "dashboard", "js", "dashboard-data.js")


def load_raw(name):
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
    json_str = content[content.index("{") : content.rindex("}") + 1]
    return json.loads(json_str)


def save_dashboard_data(data):
    js = "// Auto-generated — do not edit manually\n"
    js += f'// Generated: {datetime.utcnow().isoformat()}+00:00\n'
    js += "const DASHBOARD_DATA = " + json.dumps(data, indent=2, ensure_ascii=False) + ";\n"
    with open(JS_PATH, "w") as f:
        f.write(js)
    print(f"Saved {JS_PATH} ({os.path.getsize(JS_PATH):,} bytes)")


def get_period_range(period_key, data):
    p = data["periods"][period_key]
    start = datetime.strptime(p["start"], "%Y-%m-%d")
    end = datetime.utcnow()
    return start, end


def enrich_call_direction(data):
    """Add outbound/inbound call breakdown per period and per team member."""
    calls = load_raw("calls.json")
    owner_map = data["owner_map"]

    for pk in data["periods"]:
        start, end = get_period_range(pk, data)
        period = data["periods"][pk]

        outbound = 0
        inbound = 0
        connected = 0
        outbound_by_owner = defaultdict(int)
        inbound_by_owner = defaultdict(int)
        connected_by_owner = defaultdict(int)
        total_by_owner = defaultdict(int)

        for c in calls:
            p = c.get("properties", c)
            ts = parse_date(p.get("hs_timestamp") or p.get("hs_createdate") or p.get("createdate"))
            if not ts or ts < start or ts > end:
                continue

            direction = (p.get("hs_call_direction") or "").upper()
            status = (p.get("hs_call_status") or "").upper()
            oid = str(p.get("hubspot_owner_id", ""))

            if direction == "OUTBOUND":
                outbound += 1
                outbound_by_owner[oid] += 1
            elif direction == "INBOUND":
                inbound += 1
                inbound_by_owner[oid] += 1

            if status == "COMPLETED":
                connected += 1
                connected_by_owner[oid] += 1

            total_by_owner[oid] += 1

        period["calls"]["outbound"] = outbound
        period["calls"]["inbound"] = inbound
        period["calls"]["connected"] = connected
        connect_rate = round(connected / max(outbound + inbound, 1) * 100, 1)
        period["calls"]["connect_rate"] = connect_rate

        for tm in period["team"]:
            oid = tm["owner_id"]
            tm["calls_outbound"] = outbound_by_owner.get(oid, 0)
            tm["calls_inbound"] = inbound_by_owner.get(oid, 0)
            tm["calls_connected"] = connected_by_owner.get(oid, 0)
            total = total_by_owner.get(oid, 0)
            tm["connect_rate"] = round(connected_by_owner.get(oid, 0) / max(total, 1) * 100, 1)

    print("  + Call direction breakdown added")


def enrich_weighted_pipeline(data):
    """Add weighted pipeline value using deal stage probability."""
    deals = load_raw("deals.json")
    stage_probs = {}
    for d in deals:
        p = d.get("properties", d)
        stage = p.get("dealstage", "")
        prob = p.get("hs_deal_stage_probability")
        if prob and stage:
            try:
                stage_probs[stage] = float(prob)
            except (ValueError, TypeError):
                pass

    for pk in data["periods"]:
        period = data["periods"][pk]
        weighted = 0
        for stage_info in period.get("pipeline", []):
            stage_name = stage_info["stage"]
            prob = None
            for sn, sp in stage_probs.items():
                if sn.lower().replace("_", " ") in stage_name.lower().replace("_", " ") or stage_name.lower() in sn.lower():
                    prob = sp
                    break
            if prob is None:
                prob = 0.5
            if stage_name in ("Closed Won",):
                prob = 1.0
            elif stage_name in ("Closed Lost", "Postponed"):
                prob = 0.0
            weighted += stage_info["value"] * prob

        period["weighted_pipeline"] = round(weighted, 2)

        for tm in period["team"]:
            tm_weighted = 0
            for ps in tm.get("pipeline", []):
                prob = 0.5
                if ps["stage"] in ("Closed Won",):
                    prob = 1.0
                elif ps["stage"] in ("Closed Lost", "Postponed"):
                    prob = 0.0
                tm_weighted += ps["value"] * prob
            tm["weighted_pipeline"] = round(tm_weighted, 2)

    print("  + Weighted pipeline added")


def _build_revenue_index():
    """Build revenue index using WM/CW entry dates from deals_revenue_dates.json."""
    rev_path = os.path.join(RAW, "deals_revenue_dates.json")
    if not os.path.exists(rev_path):
        return {}
    rev_deals = load_raw("deals_revenue_dates.json")
    index = {}
    for d in rev_deals:
        p = d.get("properties", d)
        deal_id = d.get("id") or str(p.get("hs_object_id", ""))
        wm = parse_date(p.get("hs_v2_date_entered_691975359")) or \
             parse_date(p.get("hs_v2_date_entered_2652426461"))
        cw = parse_date(p.get("hs_v2_date_entered_closedwon")) or \
             parse_date(p.get("hs_v2_date_entered_2652426462"))
        rev_date = min(filter(None, [wm, cw]), default=None)
        if rev_date:
            index[deal_id] = rev_date
    return index


LOST_STAGES = {"closedlost", "2652426438", "2652426463"}


def enrich_closed_deals(data):
    """Add closed deal details using WM entry date for won, closedate for lost."""
    deals = load_raw("deals.json")
    owner_map = data["owner_map"]
    rev_index = _build_revenue_index()

    for pk in data["periods"]:
        start, end = get_period_range(pk, data)
        period = data["periods"][pk]

        won_deals = []
        lost_deals = []

        # Won deals from revenue index (WM entry date)
        rev_deals_raw = load_raw("deals_revenue_dates.json") if os.path.exists(
            os.path.join(RAW, "deals_revenue_dates.json")) else []
        rev_props = {}
        for d in rev_deals_raw:
            p = d.get("properties", d)
            did = d.get("id") or str(p.get("hs_object_id", ""))
            rev_props[did] = p

        for deal_id, rev_date in rev_index.items():
            if rev_date < start or rev_date > end:
                continue
            p = rev_props.get(deal_id, {})
            create_dt = parse_date(p.get("createdate"))
            cycle_days = (rev_date - create_dt).days if create_dt else None
            amount = 0
            try:
                amount = float(p.get("amount") or 0)
            except (ValueError, TypeError):
                pass
            oid = str(p.get("hubspot_owner_id", ""))
            won_deals.append({
                "name": p.get("dealname", "Unnamed"),
                "amount": amount,
                "owner": owner_map.get(oid, "Unknown"),
                "owner_id": oid,
                "close_date": rev_date.strftime("%Y-%m-%d"),
                "cycle_days": cycle_days,
                "stage": p.get("dealstage", ""),
            })

        # Fallback: closedwon deals not in rev_index
        for d in deals:
            p = d.get("properties", d)
            did = str(p.get("hs_object_id", d.get("id", "")))
            if did in rev_index:
                continue
            stage = p.get("dealstage", "")
            if stage not in {"closedwon", "2652426437", "2652426462"}:
                continue
            close_dt = parse_date(p.get("closedate"))
            if not close_dt or close_dt < start or close_dt > end:
                continue
            create_dt = parse_date(p.get("createdate"))
            cycle_days = (close_dt - create_dt).days if create_dt else None
            amount = 0
            try:
                amount = float(p.get("amount") or 0)
            except (ValueError, TypeError):
                pass
            oid = str(p.get("hubspot_owner_id", ""))
            won_deals.append({
                "name": p.get("dealname", "Unnamed"),
                "amount": amount,
                "owner": owner_map.get(oid, "Unknown"),
                "owner_id": oid,
                "close_date": close_dt.strftime("%Y-%m-%d"),
                "cycle_days": cycle_days,
                "stage": stage,
            })

        # Lost deals (still use closedate)
        for d in deals:
            p = d.get("properties", d)
            stage = p.get("dealstage", "")
            if stage not in LOST_STAGES:
                continue
            close_dt = parse_date(p.get("closedate"))
            if not close_dt or close_dt < start or close_dt > end:
                continue
            create_dt = parse_date(p.get("createdate"))
            cycle_days = (close_dt - create_dt).days if create_dt else None
            amount = 0
            try:
                amount = float(p.get("amount") or 0)
            except (ValueError, TypeError):
                pass
            oid = str(p.get("hubspot_owner_id", ""))
            lost_deals.append({
                "name": p.get("dealname", "Unnamed"),
                "amount": amount,
                "owner": owner_map.get(oid, "Unknown"),
                "owner_id": oid,
                "close_date": p.get("closedate", "")[:10],
                "cycle_days": cycle_days,
                "stage": stage,
                "lost_reason": p.get("closed_lost_reason", ""),
            })

        won_deals.sort(key=lambda x: x["amount"], reverse=True)
        lost_deals.sort(key=lambda x: x["amount"], reverse=True)

        period["closed_won_deals"] = won_deals[:50]
        period["closed_lost_deals"] = lost_deals[:50]

    print("  + Closed deal details added (WM entry date logic)")


def enrich_proposal_rate(data):
    """Add proposal-to-won rate. Proposal stage = deals that reached 'Proposal Sent' or 'Angebot'."""
    for pk in data["periods"]:
        period = data["periods"][pk]
        proposal_stages = ["Proposal Sent", "Proposal sent", "Angebot", "Angebot erstellt"]
        proposal_count = 0
        for s in period.get("pipeline", []):
            if any(ps.lower() in s["stage"].lower() for ps in proposal_stages):
                proposal_count += s["count"]

        won = period["revenue"]["won_count"]
        total_past_proposal = proposal_count + won + period["revenue"]["lost_count"]
        period["proposal_to_won_rate"] = round(won / max(total_past_proposal, 1) * 100, 1)
        period["proposal_count"] = proposal_count

    print("  + Proposal-to-Won rate added")


def enrich_efficiency_metrics(data):
    """Add derived efficiency metrics: activity per deal, revenue per call, lead value."""
    for pk in data["periods"]:
        period = data["periods"][pk]
        total_activities = period["calls"]["total"] + period["emails"]["sent"] + period["meetings"]["total"]
        total_deals = period["revenue"]["won_count"] + period["revenue"]["lost_count"]
        open_deals = period.get("pipeline_open_deals", 0)

        period["activity_per_deal"] = round(total_activities / max(total_deals, 1), 1)
        period["revenue_per_call"] = round(period["revenue"]["total"] / max(period["calls"]["total"], 1), 2)
        period["lead_value"] = round(period["revenue"]["total"] / max(total_deals + open_deals, 1), 2)

        for tm in period["team"]:
            tm_activities = tm["calls"] + tm["emails_sent"] + tm["meetings"]
            tm_deals = tm["deals_won"] + tm["deals_lost"]
            tm["activity_per_deal"] = round(tm_activities / max(tm_deals, 1), 1)
            tm["revenue_per_call"] = round(tm["revenue"] / max(tm["calls"], 1), 2)

    print("  + Efficiency metrics added")


def enrich_emails_by_rep_monthly(data):
    """Add monthly email breakdown per rep for Marketing page."""
    emails = load_raw("emails.json")
    owner_map = data["owner_map"]

    for pk in data["periods"]:
        start, end = get_period_range(pk, data)
        monthly_emails = defaultdict(lambda: defaultdict(lambda: {"sent": 0, "received": 0}))

        for e in emails:
            p = e.get("properties", e)
            ts = parse_date(p.get("hs_timestamp") or p.get("hs_createdate") or p.get("createdate"))
            if not ts or ts < start or ts > end:
                continue
            oid = str(p.get("hubspot_owner_id", ""))
            month_key = ts.strftime("%Y-%m")
            direction = (p.get("hs_email_direction") or "").upper()
            if direction == "INCOMING_EMAIL":
                monthly_emails[month_key][oid]["received"] += 1
            else:
                monthly_emails[month_key][oid]["sent"] += 1

        result = []
        for month in sorted(monthly_emails.keys()):
            by_owner = {}
            for oid, counts in monthly_emails[month].items():
                name = owner_map.get(oid, f"ID:{oid}")
                by_owner[name] = counts
            result.append({"month": month, "by_owner": by_owner})

        data["periods"][pk]["emails_by_rep_monthly"] = result

    print("  + Emails by rep monthly added")


def enrich_connect_rate_weekly(data):
    """Add weekly connect rate trend for Team page."""
    calls = load_raw("calls.json")

    for pk in data["periods"]:
        start, end = get_period_range(pk, data)
        weekly = defaultdict(lambda: {"total": 0, "connected": 0})

        for c in calls:
            p = c.get("properties", c)
            ts = parse_date(p.get("hs_timestamp") or p.get("hs_createdate"))
            if not ts or ts < start or ts > end:
                continue
            week_key = ts.strftime("%Y-W%W")
            status = (p.get("hs_call_status") or "").upper()
            weekly[week_key]["total"] += 1
            if status == "COMPLETED":
                weekly[week_key]["connected"] += 1

        result = []
        for wk in sorted(weekly.keys()):
            d = weekly[wk]
            rate = round(d["connected"] / max(d["total"], 1) * 100, 1)
            result.append({"week": wk, "total": d["total"], "connected": d["connected"], "rate": rate})

        data["periods"][pk]["connect_rate_weekly"] = result[-12:]

    print("  + Connect rate weekly trend added")


def enrich_products_closed(data):
    """Add closed deals by product table using WM entry date for revenue recognition."""
    deals = load_raw("deals.json")
    line_items = load_raw("line_items.json")
    rev_index = _build_revenue_index()

    li_by_deal = defaultdict(list)
    for li in line_items:
        p = li.get("properties", li)
        assocs = li.get("associations", {})
        for ak, av in assocs.items():
            if "deal" in ak.lower():
                results = av.get("results", [])
                for r in results:
                    li_by_deal[str(r.get("id", ""))].append(p)

    deals_by_id = {}
    for d in deals:
        p = d.get("properties", d)
        did = str(p.get("hs_object_id", d.get("id", "")))
        deals_by_id[did] = p

    for pk in data["periods"]:
        start, end = get_period_range(pk, data)
        product_deals = defaultdict(lambda: {"count": 0, "revenue": 0, "list_price": 0, "deals": []})

        # Revenue deals from WM index
        for deal_id, rev_date in rev_index.items():
            if rev_date < start or rev_date > end:
                continue
            p = deals_by_id.get(deal_id)
            if not p:
                continue

            items = li_by_deal.get(deal_id, [])
            if not items:
                product_deals["Unknown Product"]["count"] += 1
                try:
                    amt = float(p.get("amount") or 0)
                except (ValueError, TypeError):
                    amt = 0
                product_deals["Unknown Product"]["revenue"] += amt
            for item in items:
                name = item.get("name", item.get("hs_product_id", "Unknown"))
                try:
                    price = float(item.get("price", 0) or 0)
                    qty = float(item.get("quantity", 1) or 1)
                    lp = float(item.get("hs_recurring_billing_start_date") or item.get("amount") or price * qty)
                except (ValueError, TypeError):
                    price = 0
                    qty = 1
                    lp = 0
                product_deals[name]["count"] += 1
                product_deals[name]["revenue"] += price * qty
                product_deals[name]["list_price"] += lp

        # Fallback: closedwon deals not in rev_index
        for deal_id, p in deals_by_id.items():
            if deal_id in rev_index:
                continue
            stage = p.get("dealstage", "")
            if stage not in {"closedwon", "2652426437", "2652426462"}:
                continue
            close_dt = parse_date(p.get("closedate"))
            if not close_dt or close_dt < start or close_dt > end:
                continue
            items = li_by_deal.get(deal_id, [])
            if not items:
                product_deals["Unknown Product"]["count"] += 1
                try:
                    amt = float(p.get("amount") or 0)
                except (ValueError, TypeError):
                    amt = 0
                product_deals["Unknown Product"]["revenue"] += amt
            for item in items:
                name = item.get("name", item.get("hs_product_id", "Unknown"))
                try:
                    price = float(item.get("price", 0) or 0)
                    qty = float(item.get("quantity", 1) or 1)
                    lp = float(item.get("amount") or price * qty)
                except (ValueError, TypeError):
                    price = 0
                    qty = 1
                    lp = 0
                product_deals[name]["count"] += 1
                product_deals[name]["revenue"] += price * qty
                product_deals[name]["list_price"] += lp

        result = [{"product": k, **v} for k, v in sorted(product_deals.items(), key=lambda x: -x[1]["revenue"])]
        data["periods"][pk]["closed_deals_by_product"] = result[:30]

    print("  + Closed deals by product added (WM entry date logic)")


def enrich_stage_conversion_mom(data):
    """Add month-over-month stage conversion dynamics for Analytics page."""
    deals = load_raw("deals.json")

    for pk in data["periods"]:
        start, end = get_period_range(pk, data)
        monthly_stages = defaultdict(lambda: defaultdict(int))

        for d in deals:
            p = d.get("properties", d)
            create_dt = parse_date(p.get("createdate"))
            if not create_dt or create_dt < start or create_dt > end:
                continue
            stage = p.get("dealstage", "unknown")
            month_key = create_dt.strftime("%Y-%m")
            monthly_stages[month_key][stage] += 1

        result = []
        for month in sorted(monthly_stages.keys()):
            stages = dict(monthly_stages[month])
            result.append({"month": month, "stages": stages})

        data["periods"][pk]["stage_conversion_mom"] = result

    print("  + Stage conversion MoM added")


def main():
    print("Loading dashboard data...")
    data = load_dashboard_data()

    print("Enriching with raw HubSpot data...")
    enrich_call_direction(data)
    enrich_weighted_pipeline(data)
    enrich_closed_deals(data)
    enrich_proposal_rate(data)
    enrich_efficiency_metrics(data)
    enrich_emails_by_rep_monthly(data)
    enrich_connect_rate_weekly(data)
    enrich_products_closed(data)
    enrich_stage_conversion_mom(data)

    print("Saving enriched data...")
    save_dashboard_data(data)
    print("Done!")


if __name__ == "__main__":
    main()
