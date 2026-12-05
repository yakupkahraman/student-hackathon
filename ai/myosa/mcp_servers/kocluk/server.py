"""kocluk: guvenilir rehber metinleri ve hastaya ozel yontem basari skorlari."""
import json

from myosa.common import db, embedding, session
from myosa.common.errors import err, ok
from myosa.common.server_base import RefakatServer
from myosa.data.guidance import load_guidance
from myosa.mcp_servers.hafiza.kisiler import norm

srv = RefakatServer("kocluk")

_UNDER_TRIED = 5   # bu sayidan az denenen yontem 'dene_bunu' adayi


def _rate(tried: int, succeeded: int) -> float:
    return round((succeeded + 1) / (tried + 2), 3)


@srv.tool()
def search_guidance(query: str, limit: int = 3) -> dict:
    """Güvenilir bakım rehberlerinde (alz.org, NIA, DICE) anlamsal arama yapar."""
    if not query or not query.strip():
        return err("invalid", "Arama metni boş")
    load_guidance()
    q = embedding.embed(query)
    scored = []
    for g in db.query("SELECT * FROM guidance"):
        emb = json.loads(g["embedding"]) if g["embedding"] else None
        if emb:
            scored.append((embedding.cosine(q, emb), g))
    scored.sort(key=lambda x: -x[0])
    sonuc = [{"baslik": g["title"], "icerik": g["content"], "kaynak": g["source"], "skor": round(s, 3)}
             for s, g in scored[:max(1, limit)] if s > 0]
    if not sonuc:
        return err("not_found", "İlgili rehber bulunamadı")
    return ok(sonuclar=sonuc)


@srv.tool()
def get_strategy_scores() -> dict:
    """Bu hastada denenen yöntemlerin başarı oranı (en iyi önce) ve az denenmiş bir yöntem önerisi (dene_bunu)."""
    pid = session.current().patient_id
    rows = db.query("SELECT * FROM strategies WHERE patient_id=?", (pid,))
    if not rows:
        return err("insufficient_data", "Henüz denenmiş yöntem yok")
    skorlar = [{"yontem": r["name"], "aciklama": r["description"], "denenen": r["tried"],
                "ise_yarayan": r["succeeded"], "basari_orani": _rate(r["tried"], r["succeeded"])} for r in rows]
    skorlar.sort(key=lambda x: (-x["basari_orani"], -x["denenen"], x["yontem"]))
    aday = sorted((s for s in skorlar if s["denenen"] < _UNDER_TRIED), key=lambda s: (s["denenen"], s["yontem"]))
    dene = None
    if aday:
        dene = {"yontem": aday[0]["yontem"], "aciklama": aday[0]["aciklama"], "denenen": aday[0]["denenen"],
                "neden": "Az denendi; işe yarayıp yaramadığını görmek için bir şans verin."}
    return ok(skorlar=skorlar, dene_bunu=dene)


@srv.tool(write=True)
def record_strategy_outcome(strategy_name: str, worked: bool | None = None, note: str | None = None) -> dict:
    """Bir yöntemin denendiğini ve işe yarayıp yaramadığını kaydeder (worked boşsa sonuç henüz bilinmiyor)."""
    name = (strategy_name or "").strip()
    if not name:
        return err("invalid", "Yöntem adı boş")
    pid = session.current().patient_id
    # buyuk-kucuk harf ve Turkce karakter duyarsiz eslesme Python'da yapilir (SQL'de lower() Turkce'de tutarsiz)
    row = next((r for r in db.query("SELECT * FROM strategies WHERE patient_id=?", (pid,))
                if norm(r["name"]) == norm(name)), None)
    if row is None:
        sid = db.insert("strategies", {"patient_id": pid, "name": name, "tried": 0, "succeeded": 0})
        row = {"id": sid, "name": name, "tried": 0, "succeeded": 0}
        yeni = True
    else:
        yeni = False
    db.insert("strategy_outcomes", {"patient_id": pid, "strategy_id": row["id"], "ts": session.now_iso(),
                                    "worked": None if worked is None else int(bool(worked)), "note": note})
    if worked is not None:
        db.execute("UPDATE strategies SET tried=?, succeeded=? WHERE id=?",
                   (int(row["tried"] or 0) + 1, int(row["succeeded"] or 0) + (1 if worked else 0), row["id"]))
    row = db.one("SELECT * FROM strategies WHERE id=?", (row["id"],))
    return ok(yontem=row["name"], yeni_yontem=yeni, denenen=row["tried"], ise_yarayan=row["succeeded"],
              basari_orani=_rate(row["tried"], row["succeeded"]), sonuc_bilinmiyor=worked is None)


@srv.tool()
def get_dice_template() -> dict:
    """DICE yöntemi (Tanımla, Araştır, Oluştur, Değerlendir) adımlarını Türkçe şablon olarak verir."""
    return ok(kaynak="DICE yöntemi (UC Davis / WeCareAdvisor)", adimlar=[
        {"adim": "D - Tanımla (Describe)", "sorular": ["Tam olarak ne oldu?", "Ne zaman, nerede, kimlerle?", "Öncesinde ne vardı?"]},
        {"adim": "I - Araştır (Investigate)", "sorular": ["Ağrı, açlık, susuzluk, yorgunluk olabilir mi?", "Ortam gürültülü, karanlık ya da kalabalık mıydı?", "Rutinde değişiklik oldu mu? Gerekirse doktora danışın."]},
        {"adim": "C - Oluştur (Create)", "sorular": ["Nedene uygun hangi küçük değişiklik denenebilir?", "Ortam, rutin ya da iletişimde ne yumuşatılabilir?"]},
        {"adim": "E - Değerlendir (Evaluate)", "sorular": ["Denenen yöntem işe yaradı mı?", "Yaramadıysa sıradaki yol ne olsun?"]},
    ])


if __name__ == "__main__":
    srv.run()
