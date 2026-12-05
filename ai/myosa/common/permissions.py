"""Rol tabanli arac listesi. Her ajan sadece izinli araclari gorur.

Ayni tablo iki yerde kullanilir:
  1. Ajan tarafinda: MCP tool_filter ile izinsiz araclar listede hic gorunmez.
  2. Sunucu tarafinda: izinsiz cagri 'forbidden' doner (ikinci kilit).
"""
ROLE_TOOLS: dict[str, set[str]] = {
    "hasta": {
        "hafiza.find_person", "hafiza.get_person_context", "hafiza.search_memories",
        "bakim.get_today_schedule", "bakim.get_current_activity", "bakim.get_medication_status",
        "bakim.log_medication_taken",
        "bildirim.speak_to_patient",
        "konum.get_current_location", "konum.get_route_home",
        "algi.identify_person",
    },
    "cikarim": {
        "hafiza.find_person", "hafiza.search_memories", "hafiza.propose_memory", "hafiza.log_recall",
    },
    "gozetim": {
        "analiz.*", "giyilebilir.*",
        "konum.get_current_location", "konum.check_safe_zone",
        "kocluk.get_strategy_scores", "kocluk.record_strategy_outcome",
        "bakim.get_today_schedule", "bakim.record_observation",
        "bildirim.speak_to_patient", "bildirim.notify_family", "bildirim.schedule_reminder",
    },
    "bakim_veren": {
        "analiz.*", "kocluk.*", "rapor.*",
        "giyilebilir.get_vitals_summary", "giyilebilir.get_sleep",
        "hafiza.find_person", "hafiza.get_person_context", "hafiza.search_memories",
        "hafiza.list_pending", "hafiza.review_memory", "hafiza.get_forgetting_log",
        "bakim.get_today_schedule", "bakim.get_medication_status", "bakim.record_observation",
        "bildirim.schedule_reminder",
    },
    "rapor": {
        "analiz.*", "rapor.*", "hafiza.get_forgetting_log", "hafiza.list_pending",
        "bakim.get_medication_status", "giyilebilir.get_vitals_summary", "giyilebilir.get_sleep",
        "konum.get_location_events",
    },
    "arastirma": {"arastirma.*"},
    "aile": {"hafiza.list_pending", "hafiza.review_memory", "kocluk.record_strategy_outcome"},
    # Kural motoru: model degil, sabit kod. Acil bildirimi sadece o gonderebilir.
    "kural": {"bildirim.*", "konum.*", "giyilebilir.*", "bakim.*"},
    # Testler ve yerel yonetim araclari icin
    "sistem": {"*"},
}


def allowed(role: str, server: str, tool: str) -> bool:
    perms = ROLE_TOOLS.get(role, set())
    return "*" in perms or f"{server}.*" in perms or f"{server}.{tool}" in perms


def servers_for(role: str) -> set[str]:
    perms = ROLE_TOOLS.get(role, set())
    if "*" in perms:
        return {"hafiza", "bakim", "bildirim", "analiz", "giyilebilir", "konum", "kocluk", "rapor", "arastirma", "algi"}
    return {p.split(".", 1)[0] for p in perms}
