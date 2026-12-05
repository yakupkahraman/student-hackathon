"""Kocluk icin kisa, Turkce rehber metinleri.

Metinler herkese acik bakim veren tavsiyelerinden OZETLENMIS ve yeniden yazilmistir
(birebir alinti degildir). Tibbi veya ilac tavsiyesi icermez; doktora danisma yonlendirmesi vardir.
"""
from myosa.common import db, embedding
from myosa.data.toplu import toplu_ekle

ALZ = "Alzheimer's Association (alz.org)"
NIA = "National Institute on Aging (nia.nih.gov)"
DICE = "DICE yöntemi (UC Davis / WeCareAdvisor)"

GUIDANCE: list[dict] = [
    {"title": "Akşam huzursuzluğu: gün ışığı ve düzen", "source": ALZ, "tags": "akşam,huzursuzluk,sundowning",
     "content": "Akşama doğru artan huzursuzluk sık görülür. Gündüz dışarıda vakit geçirmek, günün düzenini sabit tutmak ve öğleden sonra yorucu işlerden kaçınmak akşamı kolaylaştırabilir."},
    {"title": "Akşam saatlerinde ortamı yatıştırın", "source": NIA, "tags": "akşam,huzursuzluk,ortam",
     "content": "Hava kararırken evin ışıklarını erkenden yakın, gölge oluşturan köşeleri aydınlatın, televizyon ve gürültüyü azaltın. Sakin müzik ve tanıdık bir ortam gerginliği düşürebilir."},
    {"title": "Kafein ve ağır yemeği akşama bırakmayın", "source": ALZ, "tags": "akşam,uyku,beslenme",
     "content": "Çay ve kahveyi öğleden sonra azaltmak, büyük yemeği öğlene almak ve akşam hafif bir şeyler vermek uykuyu ve akşam sakinliğini destekleyebilir."},
    {"title": "Huzursuz anda önce duyguya karşılık verin", "source": NIA, "tags": "huzursuzluk,iletişim,sakinlik",
     "content": "Kişi huzursuzken mantıkla ikna etmeye çalışmak yerine sakin bir sesle duygusunu kabul edin: 'Endişelendiğini görüyorum, yanındayım.' Yavaş konuşun, kısa cümle kurun."},
    {"title": "Tartışmayın, düzeltmeyin", "source": ALZ, "tags": "iletişim,tartışma,huzursuzluk",
     "content": "Yanlış bir şeyi savunduğunda doğrusunu kanıtlamaya çalışmak genellikle gerginliği artırır. Konuyu nazikçe değiştirmek veya duyguya odaklanmak daha iyi sonuç verir."},
    {"title": "Aynı soruyu tekrar sormak", "source": NIA, "tags": "tekrar,soru,hafıza",
     "content": "Aynı soru tekrar geldiğinde cevabı sabırla, her seferinde ilk kez soruluyormuş gibi verin. Cevabı büyük harfli bir not ya da takvim gibi görünür bir yere asmak yardımcı olabilir."},
    {"title": "Tekrar eden soruların arkasındaki ihtiyaç", "source": DICE, "tags": "tekrar,soru,ihtiyaç",
     "content": "Tekrarlayan soru çoğu zaman güvensizlik, yalnızlık veya merak gibi bir ihtiyacı gösterir. Soruyu cevaplarken kısa bir sarılma, ilgi veya bir işle meşgul etme de deneyin."},
    {"title": "Eski anılar ve şarkılarla bağ kurun", "source": ALZ, "tags": "müzik,anı,sakinlik,huzursuzluk",
     "content": "Kişinin gençliğinden sevdiği şarkılar, fotoğraflar ve hikâyeler genellikle iyi hatırlanır. Birlikte şarkı söylemek veya albüme bakmak huzursuzluk anında dikkati yumuşakça başka yöne çeker."},
    {"title": "Anlamlı ve basit işler verin", "source": NIA, "tags": "etkinlik,meşguliyet,huzursuzluk",
     "content": "Eskiden yaptığı işlere benzer basit etkinlikler (katlama, düğme dizme, çiçek sulama, kumaş sıralama) amaç duygusu verir. Başarısızlık hissettirmeyecek kadar kolay tutun."},
    {"title": "Kaybolma riski ve güvenlik", "source": ALZ, "tags": "kaybolma,dolaşma,güvenlik,wandering",
     "content": "Kaybolma eğilimi olan kişide kapı ve çıkışları gözden geçirin, üzerinde adres ve telefon bilgisi bulunsun, komşuları bilgilendirin. Dolaşma çoğu zaman bir amaç arıyordur: acıkma, sıkılma, bir yere gitme isteği."},
    {"title": "Dışarı çıkmak istediğinde", "source": NIA, "tags": "kaybolma,dolaşma,yürüyüş",
     "content": "Dışarı çıkma isteğini hemen engellemek yerine 'Birlikte çıkalım mı?' diyerek eşlik edin, kısa bir yürüyüşe çevirin. Düzenli gündüz yürüyüşü akşam dolaşma ihtiyacını azaltabilir."},
    {"title": "Kaybolan kişiyi bulma planı", "source": ALZ, "tags": "kaybolma,acil,güvenlik",
     "content": "Kişi kaybolduğunda önce evin çevresine ve sevdiği yerlere bakın; kısa sürede bulunamazsa vakit kaybetmeden yakınlarınıza ve acil yardım hattına haber verin. Güncel bir fotoğrafı hazır tutun."},
    {"title": "Uyku düzeni için gündüz ışığı", "source": NIA, "tags": "uyku,gece,rutin",
     "content": "Sabah gün ışığı, gündüz hareket ve sabit yatış saati uyku düzenini destekler. Gündüz uzun uykulardan kaçınmak ve yatmadan önce sakin bir rutin kurmak gece uyanmalarını azaltabilir."},
    {"title": "DICE: Tanımla ve araştır", "source": DICE, "tags": "dice,davranış,yöntem",
     "content": "Davranışı önce ayrıntılı tanımlayın: ne, ne zaman, nerede, kiminle. Sonra nedenini araştırın: ağrı, açlık, yorgunluk, ortam, ilaç değişikliği, sıkıntı. Bir sağlık sorunu şüphesi varsa doktora danışın."},
    {"title": "DICE: Oluştur ve değerlendir", "source": DICE, "tags": "dice,davranış,yöntem",
     "content": "Nedene uygun küçük bir değişiklik deneyin: ortamı sadeleştirin, rutini ayarlayın, iletişimi yumuşatın. Sonra işe yarayıp yaramadığına bakın; yaramadıysa başka bir yol deneyin."},
    {"title": "Sevdiği şarkılarla sakinleşme", "source": ALZ, "tags": "müzik,şarkı,sakinlik,akşam,huzursuzluk",
     "content": "Gençlik yıllarının tanıdık şarkılarını düşük sesle açmak, çoğu kişide gerginliği azaltır. Şarkıya eşlik etmesine izin verin; sözleri hatırlamak ona başarı hissi verir."},
    {"title": "Eski mesleği ve el işini konuşmak", "source": NIA, "tags": "meslek,dikiş,anı,sakinlik,etkinlik",
     "content": "Yıllarca yaptığı işten söz etmek (dikiş, kumaş, ölçü almak) kişiye değer verildiğini hissettirir. Soru sorun, anlattıklarını dinleyin; eline kumaş parçası ya da düğme vermek de yatıştırabilir."},
    {"title": "Torun fotoğrafları ve aile albümü", "source": ALZ, "tags": "fotoğraf,torun,aile,anı,sakinlik",
     "content": "Sevilen çocukların fotoğraflarına birlikte bakmak, adlarını ve küçük hikâyelerini anmak sıcak bir bağ kurar. Fotoğrafı hatırlamasa bile duyguya eşlik edin, hatırlamadığını vurgulamayın."},
    {"title": "Vefat eden yakınını soran kişiye", "source": ALZ, "tags": "vefat,yas,eş,soru,iletişim",
     "content": "Vefat etmiş bir yakınını soran kişiye çoğu zaman haberi yeniden vermek acı yaşatır. Doğruyu yumuşak bir dille söylemek, özlemine karşılık vermek ve o kişiyle ilgili güzel bir anıya yönelmek daha iyi gelir. Yalan söylemeyin; konu tekrar ağırlaşırsa doktorunuza danışın."},
    {"title": "Bakım verenin kendine de bakması", "source": ALZ, "tags": "bakım veren,yorgunluk,destek",
     "content": "Yorgun bir bakım veren sakin kalmakta zorlanır. Yardım istemek, kısa molalar vermek ve destek gruplarından faydalanmak hem sizi hem sevdiğiniz kişiyi korur."},
]


def guidance_satirlari() -> list[list]:
    """guidance tablosu satirlari: [id, title, content, source, tags, embedding]."""
    return [[db.new_id(), g["title"], g["content"], g["source"], g["tags"],
             [round(x, 4) for x in embedding.embed(g["title"] + " " + g["content"] + " " + g["tags"])]]
            for g in GUIDANCE]


GUIDANCE_KOLONLAR = ["id", "title", "content", "source", "tags", "embedding"]


def load_guidance(yenile: bool = False) -> int:
    """Tablo bossa (ya da yenile=True ise) rehber metinlerini embedding ile ekler; eklenen sayiyi dondurur."""
    if yenile:
        db.execute("DELETE FROM guidance WHERE id IS NOT NULL")  # Supabase pg_safeupdate WHERE'siz DELETE'i reddeder
    elif db.one("SELECT id FROM guidance LIMIT 1"):
        return 0
    return toplu_ekle("guidance", GUIDANCE_KOLONLAR, guidance_satirlari())
