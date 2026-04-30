"""
Message templates with slot-filling — deterministic message generation.

Each trigger family has templates that get filled with real data from
the contexts. No LLM needed. Templates are designed to hit all 5 scoring
dimensions: specificity, category fit, merchant fit, trigger relevance,
engagement compulsion.
"""
from typing import Optional


# ─── Trigger kind → family mapping ──────────────────────────────────────────

KIND_TO_FAMILY = {
    "research_digest": "KNOWLEDGE", "regulation_change": "KNOWLEDGE",
    "category_trend_movement": "KNOWLEDGE", "category_research_digest_release": "KNOWLEDGE",
    "festival_upcoming": "EVENT", "weather_heatwave": "EVENT",
    "local_news_event": "EVENT", "ipl_match_today": "EVENT", "supply_alert": "EVENT",
    "perf_dip": "PERFORMANCE", "perf_spike": "PERFORMANCE",
    "seasonal_perf_dip": "PERFORMANCE", "milestone_reached": "PERFORMANCE",
    "review_theme_emerged": "PERFORMANCE",
    "renewal_due": "LIFECYCLE", "dormant_with_vera": "LIFECYCLE",
    "recall_due": "RECALL", "customer_lapsed_soft": "RECALL",
    "customer_lapsed_hard": "RECALL", "appointment_tomorrow": "RECALL",
    "chronic_refill_due": "RECALL",
    "wedding_package_followup": "RELATIONSHIP", "bridal_followup": "RELATIONSHIP",
    "active_planning_intent": "RELATIONSHIP",
    "curious_ask_due": "CURIOSITY",
    "competitor_opened": "COMPETITIVE",
}


def family_for(kind: str) -> str:
    return KIND_TO_FAMILY.get(kind, "PERFORMANCE")


# ─── Slot extraction helpers ────────────────────────────────────────────────

def _owner(merchant: dict) -> str:
    ident = merchant.get("identity", {})
    return ident.get("owner_first_name") or ident.get("name", "")


def _name(merchant: dict) -> str:
    return merchant.get("identity", {}).get("name", "")


def _locality(merchant: dict) -> str:
    return merchant.get("identity", {}).get("locality", "")


def _wants_hindi(merchant: dict, customer: Optional[dict] = None) -> bool:
    langs = merchant.get("identity", {}).get("languages", [])
    if customer:
        pref = customer.get("identity", {}).get("language_pref", "")
        if "hi" in pref or "mix" in pref:
            return True
    return "hi" in langs


def _active_offers(merchant: dict) -> list[str]:
    return [o.get("title", "") for o in merchant.get("offers", []) if o.get("status") == "active"]


def _first_offer(merchant: dict) -> str:
    offers = _active_offers(merchant)
    return offers[0] if offers else ""


def _cust_name(customer: Optional[dict]) -> str:
    if not customer:
        return ""
    return customer.get("identity", {}).get("name", "")


def _get_digest_item(trigger: dict, category: dict) -> Optional[dict]:
    """Resolve the digest item referenced by a trigger."""
    payload = trigger.get("payload", {})
    item_id = payload.get("top_item_id")
    if not item_id:
        return None
    for d in category.get("digest", []):
        if d.get("id") == item_id:
            return d
    return None


# ─── Template filling ───────────────────────────────────────────────────────

def _hi_mix(text: str, use_hindi: bool) -> str:
    """Apply light Hindi-English code-mix substitutions if needed."""
    if not use_hindi:
        return text
    subs = [
        ("Want me to", "Kya main"),
        ("want me to", "kya main"),
        ("Would you like", "Kya aap chahenge"),
        ("Should I", "Kya main"),
        ("should I", "kya main"),
        ("Let me know", "Bata dijiye"),
        ("let me know", "bata dijiye"),
        ("Here's what", "Yeh raha"),
        ("Got it", "Samajh gayi"),
        ("Ready for you", "Aapke liye ready hai"),
        ("available", "available hai"),
        ("for you", "aapke liye"),
    ]
    for en, hi in subs:
        if en in text:
            text = text.replace(en, hi, 1)
            break
    return text


def fill(
    category: dict,
    merchant: dict,
    trigger: dict,
    customer: Optional[dict] = None,
) -> dict:
    """
    Pure function. Picks the right template for this trigger family + category,
    fills slots with real data, returns {body, cta, rationale, template_params}.
    """
    kind = trigger.get("kind", "unknown")
    family = family_for(kind)
    payload = trigger.get("payload", {})
    use_hindi = _wants_hindi(merchant, customer)
    owner = _owner(merchant)
    name = _name(merchant)
    locality = _locality(merchant)
    offer = _first_offer(merchant)

    # Dispatch to family-specific template builder
    builder = _FAMILY_BUILDERS.get(family, _build_generic)
    result = builder(category, merchant, trigger, customer, payload, owner, name, locality, offer)

    # Apply Hindi mix if needed
    result["body"] = _hi_mix(result["body"], use_hindi)

    return result


# ─── Family-specific template builders ──────────────────────────────────────

def _build_knowledge(cat, mer, trg, cust, payload, owner, name, loc, offer):
    item = _get_digest_item(trg, cat)
    if item:
        title = item.get("title", "a new update")
        source = item.get("source", "")
        trial_n = item.get("trial_n", "")
        segment = item.get("patient_segment", "your patients")
        # Anchor on merchant's customer aggregate
        agg = mer.get("customer_aggregate", {})
        cohort = ""
        if agg.get("high_risk_adult_count"):
            cohort = f"your {agg['high_risk_adult_count']} high-risk adult patients"
        elif agg.get("total_unique_ytd"):
            cohort = f"your {agg['total_unique_ytd']} patients"
        else:
            cohort = f"your {segment} patients" if segment else "your patients"

        body = (
            f"{owner}, {source.split(',')[0] if source else 'latest research'} just landed. "
            f"One item relevant to {cohort} — "
        )
        if trial_n:
            body += f"{trial_n:,}-patient trial showed " if isinstance(trial_n, int) else f"{trial_n}-patient trial showed "
        body += f"{title}. "
        body += f"Worth a look (2-min read). Want me to pull it + draft a patient message you can share?"
        if source:
            body += f" — {source}"

        return {
            "body": body,
            "cta": "open_ended",
            "rationale": f"Research digest with merchant-specific anchor ({cohort}); source-cited for credibility.",
            "template_params": [owner, title, source],
        }
    # Fallback for knowledge without digest item
    body = f"{owner}, new industry update relevant to {name}. Want me to pull the summary?"
    return {"body": body, "cta": "open_ended", "rationale": "Knowledge trigger without specific digest item.", "template_params": [owner]}


def _build_event(cat, mer, trg, cust, payload, owner, name, loc, offer):
    kind = trg.get("kind", "")

    if kind == "ipl_match_today":
        match = payload.get("match", "IPL match")
        venue = payload.get("venue", "")
        match_time = payload.get("match_time_iso", "")
        time_str = ""
        if match_time:
            try:
                from datetime import datetime
                dt = datetime.fromisoformat(match_time)
                time_str = dt.strftime("%I:%M%p").lstrip("0").lower()
            except Exception:
                time_str = "tonight"

        body = f"Quick heads-up {owner} — {match}"
        if venue:
            body += f" at {venue}"
        if time_str:
            body += f" {time_str}"
        body += ". "
        if offer:
            body += f"Push your {offer} as a match-night special — delivery orders spike on game nights. "
        else:
            body += "Match nights shift ordering to delivery. "
        body += "Want me to draft a quick Insta story + WhatsApp broadcast?"
        return {"body": body, "cta": "open_ended", "rationale": f"IPL match event ({match}) with actionable delivery push.", "template_params": [owner, match]}

    if kind == "festival_upcoming":
        festival = payload.get("festival", "")
        days = payload.get("days_until", "")
        body = f"{owner}, {festival} is {days} days away. "
        if offer:
            body += f"Your {offer} can be the anchor for a festive push. "
        body += f"Want me to draft a {festival}-themed post for your listing?"
        return {"body": body, "cta": "open_ended", "rationale": f"Festival ({festival}) with advance planning window.", "template_params": [owner, festival, str(days)]}

    if kind == "supply_alert":
        molecule = payload.get("molecule", "")
        batches = payload.get("affected_batches", [])
        mfr = payload.get("manufacturer", "")
        agg = mer.get("customer_aggregate", {})
        chronic = agg.get("chronic_rx_count", "")
        batch_str = ", ".join(batches[:3]) if batches else "affected batches"
        body = f"{owner}, urgent — voluntary recall on {molecule} batches {batch_str} by {mfr}. "
        if chronic:
            body += f"You have {chronic} chronic-Rx customers who may be affected. "
        body += "Want me to pull the filtered customer list for this molecule?"
        return {"body": body, "cta": "open_ended", "rationale": f"Supply alert ({molecule}) with customer impact count.", "template_params": [owner, molecule, batch_str]}

    # Generic event
    body = f"{owner}, heads up — event relevant to {name} in {loc}. Want me to draft a response plan?"
    return {"body": body, "cta": "open_ended", "rationale": "Generic event trigger.", "template_params": [owner]}


def _build_performance(cat, mer, trg, cust, payload, owner, name, loc, offer):
    kind = trg.get("kind", "")
    perf = mer.get("performance", {})
    delta = perf.get("delta_7d", {})

    if kind in ("perf_dip", "seasonal_perf_dip"):
        metric = payload.get("metric", "views")
        delta_pct = payload.get("delta_pct", delta.get(f"{metric}_pct", 0))
        pct_str = f"{abs(int(delta_pct * 100))}%" if isinstance(delta_pct, float) else str(delta_pct)
        is_seasonal = payload.get("is_expected_seasonal", False)
        season_note = payload.get("season_note", "")

        agg = mer.get("customer_aggregate", {})
        members = agg.get("total_active_members", "")

        body = f"{owner}, your {metric} are down {pct_str} this week"
        if is_seasonal:
            body += f" — but this is the normal seasonal dip ({season_note.replace('_', ' ')}). "
            body += "Skip extra ad spend now, save it for the rebound. "
            if members:
                body += f"Focus retention on your {members} active members. "
        else:
            body += ". "
            peer_stats = cat.get("peer_stats", {})
            if peer_stats.get("avg_ctr"):
                body += f"Peer median CTR is {peer_stats['avg_ctr']} — "
            if offer:
                body += f"your {offer} is still active, "
        body += "Want me to draft a recovery plan?"
        return {"body": body, "cta": "open_ended", "rationale": f"Performance dip ({metric} -{pct_str}) with context.", "template_params": [owner, metric, pct_str]}

    if kind == "perf_spike":
        metric = payload.get("metric", "views")
        delta_pct = payload.get("delta_pct", 0)
        pct_str = f"{int(delta_pct * 100)}%" if isinstance(delta_pct, float) else str(delta_pct)
        driver = payload.get("likely_driver", "")
        body = f"{owner}, nice — your {metric} are up {pct_str} this week"
        if driver:
            body += f", likely driven by {driver.replace('_', ' ')}"
        body += ". "
        if offer:
            body += f"Want me to extend your {offer} to ride the momentum?"
        else:
            body += "Want me to suggest an offer to amplify this?"
        return {"body": body, "cta": "open_ended", "rationale": f"Performance spike ({metric} +{pct_str}), amplification opportunity.", "template_params": [owner, metric, pct_str]}

    if kind == "milestone_reached":
        metric = payload.get("metric", "")
        value = payload.get("value_now", "")
        milestone = payload.get("milestone_value", "")
        body = f"{owner}, you're at {value} {metric.replace('_', ' ')} — just {milestone - value if isinstance(milestone, int) and isinstance(value, int) else 'a few'} away from {milestone}! "
        body += "Want me to draft a 'thank you' post to push past the milestone?"
        return {"body": body, "cta": "open_ended", "rationale": f"Milestone imminent ({metric}: {value}/{milestone}).", "template_params": [owner, str(value), str(milestone)]}

    if kind == "review_theme_emerged":
        theme = payload.get("theme", "")
        count = payload.get("occurrences_30d", 0)
        quote = payload.get("common_quote", "")
        body = f"{owner}, {count} reviews this month mention \"{theme.replace('_', ' ')}\" "
        if quote:
            body += f"(example: \"{quote}\"). "
        else:
            body += ". "
        body += "Want me to suggest a specific fix + draft a reply template?"
        return {"body": body, "cta": "open_ended", "rationale": f"Review theme ({theme}, {count} mentions) with operational fix opportunity.", "template_params": [owner, theme, str(count)]}

    return _build_generic(cat, mer, trg, cust, payload, owner, name, loc, offer)


def _build_lifecycle(cat, mer, trg, cust, payload, owner, name, loc, offer):
    kind = trg.get("kind", "")

    if kind == "renewal_due":
        days = payload.get("days_remaining", mer.get("subscription", {}).get("days_remaining", ""))
        plan = payload.get("plan", mer.get("subscription", {}).get("plan", ""))
        amount = payload.get("renewal_amount", "")
        perf = mer.get("performance", {})
        calls = perf.get("calls", 0)
        directions = perf.get("directions", 0)

        body = f"{owner} ji, {plan} plan auto-renews in {days} days"
        if amount:
            body += f" at ₹{amount:,}" if isinstance(amount, int) else f" at ₹{amount}"
        body += ". "
        if calls or directions:
            body += f"Last 30 days you got {calls} calls + {directions} directions from your listing. "
        body += "Want me to pull your 30-day performance log so you can decide?"
        return {"body": body, "cta": "open_ended", "rationale": f"Renewal due ({days}d), with ROI evidence from performance.", "template_params": [owner, str(days), plan]}

    if kind == "dormant_with_vera":
        days = payload.get("days_since_last_merchant_message", "")
        last_topic = payload.get("last_topic", "")
        # Find a fresh value-add
        signals = mer.get("signals", [])
        body = f"{owner}, it's been {days} days — "
        if signals:
            sig = signals[0].split(":")[0].replace("_", " ")
            body += f"noticed {sig} on your profile. "
        body += "Quick update: want me to check what's changed on your listing since we last spoke?"
        return {"body": body, "cta": "open_ended", "rationale": f"Dormancy winback ({days}d), leading with fresh value-add.", "template_params": [owner, str(days)]}

    return _build_generic(cat, mer, trg, cust, payload, owner, name, loc, offer)


def _build_recall(cat, mer, trg, cust, payload, owner, name, loc, offer):
    """Customer-facing recall/refill/appointment templates. send_as = merchant_on_behalf."""
    kind = trg.get("kind", "")
    cust_name = _cust_name(cust)

    if kind == "recall_due":
        service = payload.get("service_due", "check-up").replace("_", " ")
        slots = payload.get("available_slots", [])
        slot_text = ""
        if slots:
            labels = [s.get("label", "") for s in slots[:2]]
            slot_text = " ya ".join(labels) if _wants_hindi(mer, cust) else " or ".join(labels)

        body = f"Hi {cust_name}, {name} here. "
        body += f"Your {service} is due. "
        if slot_text:
            body += f"2 slots ready: {slot_text}. "
        if offer:
            body += f"{offer}. "
        if slots and len(slots) == 2:
            body += "Reply 1 or 2 to book, or tell us a time that works."
        else:
            body += "Want to book a convenient time?"
        return {"body": body, "cta": "question", "rationale": f"Recall due for {cust_name}, specific slots offered.", "template_params": [cust_name, service]}

    if kind == "chronic_refill_due":
        molecules = payload.get("molecule_list", [])
        stock_date = payload.get("stock_runs_out_iso", "")
        delivery = payload.get("delivery_address_saved", False)
        mol_str = ", ".join(molecules) if molecules else "medications"

        body = f"Namaste — {name} yahan. "
        if cust_name:
            body += f"{cust_name} ji ki "
        body += f"{len(molecules)} monthly medicines ({mol_str}) "
        if stock_date:
            try:
                from datetime import datetime
                dt = datetime.fromisoformat(stock_date.replace("Z", "+00:00"))
                body += f"{dt.strftime('%d %B')} ko khatam hongi. "
            except Exception:
                body += "jaldi khatam hongi. "
        body += "Same dose, same brand pack ready hai. "
        # Check for senior discount offer
        offers = _active_offers(mer)
        for o in offers:
            if "senior" in o.lower() or "discount" in o.lower():
                body += f"{o} applied. "
                break
        if delivery:
            body += "Free home delivery to saved address. "
        body += "Reply CONFIRM to dispatch."
        return {"body": body, "cta": "binary_yes_stop", "rationale": f"Chronic refill reminder with exact molecules and delivery.", "template_params": [mol_str]}

    if kind in ("customer_lapsed_soft", "customer_lapsed_hard"):
        days = payload.get("days_since_last_visit", "")
        prev_focus = payload.get("previous_focus", "")
        is_hard = kind == "customer_lapsed_hard"

        body = f"Hi {cust_name}, {name} here. "
        if is_hard:
            body += f"It's been {days} days — happens to most members, no judgment. "
            if prev_focus:
                body += f"Your {prev_focus.replace('_', ' ')} journey is worth picking back up. "
            body += "Want a free trial session to restart? No commitment, no auto-charge."
        else:
            body += f"It's been a while since your last visit. "
            if offer:
                body += f"We have {offer} running — "
            body += "would love to see you back. Want to book a time?"
        return {"body": body, "cta": "open_ended", "rationale": f"Lapsed customer winback ({'hard' if is_hard else 'soft'}).", "template_params": [cust_name, str(days)]}

    if kind == "appointment_tomorrow":
        body = f"Hi {cust_name}, reminder — your appointment at {name} is tomorrow. See you there!"
        return {"body": body, "cta": "open_ended", "rationale": "Appointment reminder.", "template_params": [cust_name]}

    return _build_generic(cat, mer, trg, cust, payload, owner, name, loc, offer)


def _build_relationship(cat, mer, trg, cust, payload, owner, name, loc, offer):
    kind = trg.get("kind", "")
    cust_name = _cust_name(cust)

    if kind in ("wedding_package_followup", "bridal_followup"):
        days_to = payload.get("days_to_wedding", "")
        next_step = payload.get("next_step_window_open", "").replace("_", " ")
        body = f"Hi {cust_name} 💍 {owner} from {name} here. "
        if days_to:
            body += f"{days_to} days to your wedding — "
        if next_step:
            body += f"perfect window to start the {next_step}. "
        if offer:
            body += f"{offer}. "
        body += f"Want me to block your preferred slot for the first session?"
        return {"body": body, "cta": "open_ended", "rationale": f"Bridal followup ({days_to}d to wedding), next step offer.", "template_params": [cust_name, str(days_to)]}

    if kind == "active_planning_intent":
        topic = payload.get("intent_topic", "").replace("_", " ")
        last_msg = payload.get("merchant_last_message", "")
        body = f"{owner}, here's a starter version — you can edit:\n\n"
        # Build a contextual draft based on the topic and merchant data
        if "thali" in topic or "corporate" in topic:
            offer_title = offer or "bulk package"
            body += f"{name} — {topic}\n"
            body += f"• 10 units @ special rate + free delivery\n"
            body += f"• 25+ units @ better rate + extras\n\n"
        elif "yoga" in topic or "kids" in topic:
            body += f"{name} — {topic}\n"
            body += f"• 4-week program, 3 classes/week\n"
            body += f"• Age 7-12, small batches\n\n"
        else:
            body += f"{name} — {topic} package\n\n"
        body += "Want me to draft a WhatsApp message you can send to potential customers?"
        return {"body": body, "cta": "open_ended", "rationale": f"Active planning ({topic}), delivering drafted artifact.", "template_params": [owner, topic]}

    return _build_generic(cat, mer, trg, cust, payload, owner, name, loc, offer)


def _build_curiosity(cat, mer, trg, cust, payload, owner, name, loc, offer):
    template = payload.get("ask_template", "what_service_in_demand_this_week")
    slug = cat.get("slug", "")

    body = f"Hi {owner}! Quick check — "
    if "service_in_demand" in template:
        body += f"what service has been most asked-for this week at {name}? "
    elif "feedback" in template:
        body += f"what's the one thing customers keep asking about at {name}? "
    else:
        body += f"anything interesting happening at {name} this week? "

    body += "I'll turn the answer into a Google post + a WhatsApp reply template you can use. Takes 5 min."
    return {"body": body, "cta": "question", "rationale": "Curiosity ask — low-stakes question with reciprocity upfront.", "template_params": [owner, name]}


def _build_competitive(cat, mer, trg, cust, payload, owner, name, loc, offer):
    comp_name = payload.get("competitor_name", "a new competitor")
    distance = payload.get("distance_km", "")
    their_offer = payload.get("their_offer", "")
    opened = payload.get("opened_date", "")

    body = f"FYI {owner} — {comp_name} opened {distance}km from you"
    if opened:
        body += f" ({opened})"
    body += ". "
    if their_offer:
        body += f"They're running \"{their_offer}\". "

    # Merchant's moat
    perf = mer.get("performance", {})
    reviews = mer.get("review_themes", [])
    if reviews:
        pos = [r for r in reviews if r.get("sentiment") == "pos"]
        if pos:
            body += f"Your advantage: {pos[0].get('occurrences_30d', '')} positive reviews mention \"{pos[0].get('theme', '').replace('_', ' ')}\". "

    if offer:
        body += f"Your {offer} is already stronger positioning. "
    body += "Want me to suggest a defensive action?"
    return {"body": body, "cta": "open_ended", "rationale": f"Competitor alert ({comp_name}, {distance}km), intel + moat.", "template_params": [owner, comp_name, str(distance)]}


def _build_generic(cat, mer, trg, cust, payload, owner, name, loc, offer):
    kind = trg.get("kind", "update")
    body = f"{owner}, update on {name}: {kind.replace('_', ' ')} — "
    if offer:
        body += f"you have {offer} active. "
    body += "Want me to look into this for you?"
    return {"body": body, "cta": "open_ended", "rationale": f"Generic trigger ({kind}).", "template_params": [owner]}


# ─── Reply templates ────────────────────────────────────────────────────────

def reply_auto_detected(use_hindi: bool) -> dict:
    if use_hindi:
        body = ("Samajh gayi, woh auto-reply tha. Owner/manager se direct ek minute mil "
                "sake to maine aapke liye ek specific cheez ready ki hai — bas haan/na "
                "bata dijiye?")
    else:
        body = ("Got it, that was an auto-reply. If the owner/manager can spare a minute, "
                "I have something specific ready — just say yes or no?")
    return {"action": "send", "body": body, "cta": "binary_yes_stop",
            "rationale": "Detected auto-reply; one human-targeted nudge."}


def reply_hostile() -> dict:
    return {"action": "end",
            "rationale": "Merchant signaled hostility; ending conversation per protocol."}


def reply_not_interested() -> dict:
    return {"action": "end",
            "rationale": "Merchant said not interested; respecting their decision."}


def reply_ended(reason: str) -> dict:
    return {"action": "end", "rationale": f"Conversation previously ended ({reason})."}


def reply_3_strikes() -> dict:
    return {"action": "end", "rationale": "3 unanswered nudges; gracefully exiting."}


def reply_auto_second() -> dict:
    return {"action": "end",
            "rationale": "Auto-reply detected again; merchant WA Business is canned. Ending."}


def reply_affirmative(merchant: Optional[dict], category: Optional[dict]) -> dict:
    """When merchant says yes/go ahead — switch to action mode."""
    owner = _owner(merchant) if merchant else ""
    offer = _first_offer(merchant) if merchant else ""

    body = f"Done — "
    if offer:
        body += f"sending your {offer} draft now. "
    else:
        body += "putting together the next steps. "
    body += "You'll have it in a moment."
    if owner:
        body = f"{owner}, {body[0].lower()}{body[1:]}"

    return {"action": "send", "body": body, "cta": "open_ended",
            "rationale": "Merchant affirmed; switching to action mode with deliverable."}


def reply_fallback() -> dict:
    return {"action": "send",
            "body": "Got it — let me check on that and get back to you.",
            "cta": "open_ended",
            "rationale": "Generic acknowledgment fallback."}


# ─── Dispatch table ─────────────────────────────────────────────────────────

_FAMILY_BUILDERS = {
    "KNOWLEDGE": _build_knowledge,
    "EVENT": _build_event,
    "PERFORMANCE": _build_performance,
    "LIFECYCLE": _build_lifecycle,
    "RECALL": _build_recall,
    "RELATIONSHIP": _build_relationship,
    "CURIOSITY": _build_curiosity,
    "COMPETITIVE": _build_competitive,
}
