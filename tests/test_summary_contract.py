import unittest

import app


VALID = {
    "subject": (
        "Karakeep, kişisel verileri yerel sunucuda tutan açık kaynaklı, "
        "gelişmiş bir bilgi ve yer imi yönetim uygulamasıdır."
    ),
    "mainPoint": (
        "Uygulama bağlantıları, metin notlarını ve görselleri tek bir düzenli arşivde "
        "toplayarak farklı içerik türlerinin ortak biçimde yönetilmesini sağlar. "
        "Docker tabanlı kurulum sayesinde kullanıcı altyapı, erişim, yedekleme ve "
        "kurtarma politikalarını dış hizmetlere bağımlı olmadan doğrudan yönetebilir."
    ),
    "keyDetail": (
        "Tam metin arama özelliği, büyüyen arşivlerde kayıtların başlık ve içerik üzerinden "
        "hızlı biçimde bulunmasını kolaylaştırır. Yapay zekâ entegrasyonu, kaydedilen içerikler "
        "için otomatik etiketler ve ayrıntılı Türkçe özetler üretebilir. OpenAI uyumlu servis "
        "desteği, yerel modellerin ayrı bir kalite geçidi üzerinden kullanılmasına olanak tanır. "
        "Verilerin zorunlu olarak üçüncü taraf sistemlere gönderilmemesi, gizlilik denetimini "
        "ve kullanıcıya ait yedekleme seçeneklerini belirgin biçimde güçlendirir."
    ),
    "significance": (
        "Bu mimari, veri sahipliğini korumak isteyen bireyler ve kuruluşlar için özelleştirilebilir "
        "bir alternatif sunar. Kullanıcı güncelleme, erişim ve felaket kurtarma süreçlerini kendi "
        "kurallarına göre yöneterek uzun vadeli bağımsızlık kazanır."
    ),
}


class SummaryContractTests(unittest.TestCase):
    def test_valid_summary_passes_contract(self):
        self.assertEqual(app.validate_summary_result(VALID), [])

    def test_source_marker_is_suffix(self):
        marked = app.add_summary_source_marker(VALID, "QW")
        self.assertTrue(app.compose_summary(marked).endswith("(QW)"))

    def test_marker_is_not_counted_as_contract_sentence(self):
        plain = app.compose_summary(VALID)
        self.assertGreaterEqual(app.sentence_count(plain), 7)
        self.assertLessEqual(app.sentence_count(plain), 10)


if __name__ == "__main__":
    unittest.main()
