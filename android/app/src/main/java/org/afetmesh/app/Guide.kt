package org.afetmesh.app

/**
 * İnternetsiz rehber. AFAD'ın genel deprem tavsiyelerine dayanır; tıbbi tavsiye yerine geçmez.
 * Metinler sahaya çıkmadan önce gözden geçirilmeli.
 */
object Guide {
    data class Section(val title: String, val items: List<String>)

    val sections = listOf(
        Section("Deprem anında", listOf(
            "Çök, kapan, tutun: sağlam bir masanın altına girin ya da yanına çökün, başınızı ve boynunuzu kollarınızla koruyun.",
            "Pencere, cam, dolap ve asılı eşyalardan uzak durun.",
            "Merdiven ve asansör kullanmayın; sarsıntı bitene kadar yerinizde kalın.",
            "Dışarıdaysanız binalardan, direklerden ve ağaçlardan uzak, açık bir alana geçin.",
            "Araçtaysanız köprü ve binalardan uzak, güvenli bir yerde durup araçta kalın.",
        )),
        Section("Enkaz altında kalırsanız", listOf(
            "Sakin olun, kıpırdamayın; enerjinizi ve havanızı koruyun.",
            "Bağırmak yerine borulara veya duvara vurarak ses çıkarın; düdüğünüz varsa çalın.",
            "Ağzınızı ve burnunuzu bir bezle örtün.",
            "Kibrit ya da çakmak yakmayın: gaz kaçağı olabilir.",
            "Bu uygulamadan \"Enkaz altındayım\" mesajı gönderin; sonra telefonun ekranını kapatıp pilinizi koruyun.",
        )),
        Section("Deprem sonrası", listOf(
            "Önce kendinizi, sonra çevrenizdekileri kontrol edin. Kanayan yere temiz bir bezle bastırın.",
            "Ağır yaralıyı mecbur kalmadıkça hareket ettirmeyin.",
            "Gaz, elektrik ve su vanalarını kapatın; hasarlı binaya girmeyin.",
            "Artçı sarsıntılara hazırlıklı olun; belirlenmiş toplanma alanına gidin.",
            "Durumunuzu bu uygulamadan bildirin (güvendeyseniz \"Güvendeyim\"); ekip önce acil çağrılara gider.",
        )),
        Section("Bu uygulama nasıl çalışır", listOf(
            "İnternet ve telefon şebekesi yokken de çalışır. Mahalledeki Afet Mesh düğümleri mesajınızı telsizle, birbirine aktararak kurtarma ekibine taşır.",
            "Mesaj, telefon \"Afet-Mesh\" Wi-Fi ağını görünce gönderilir. Yakında düğüm yoksa mesaj telefonda bekler, ağ görününce kendiliğinden gider (telefon yeniden başlasa bile).",
            "Android ağa bağlanmak için onay isteyebilir: \"Bağlan\"a basın.",
            "Mesaj kısadır: durumunuz, kişi sayısı, 24 harflik not ve telefonun GPS konumu.",
            "Telefon çekiyorsa 112'yi de arayın.",
        )),
        Section("Afetten önce hazırlık", listOf(
            "\"Bilgilerim\" sayfasını şimdi doldurun: afet anında yazmakla vakit kaybetmeyin.",
            "Deprem çantası: su, uzun ömürlü yiyecek, el feneri, düdük, ilk yardım malzemesi, ilaçlarınız, dolu bir güç bankası.",
            "Ailenizle bir buluşma noktası belirleyin.",
            "Ağır eşyaları ve dolapları duvara sabitleyin.",
        )),
    )

    /** Mesaj ağa iletildikten sonra duruma göre kısa tavsiyeler (portal sayfasıyla aynı). */
    fun after(code: HelpCode): List<String> = when (code) {
        HelpCode.ENKAZ -> listOf("Yerinizden kıpırdamayın, enerjinizi koruyun.", "Bağırmak yerine borulara veya duvara vurarak ses çıkarın.",
            "Ağzınızı ve burnunuzu bir bezle örtün.", "Telefonun ekranını kapatıp pilinizi koruyun.")
        HelpCode.YARALI -> listOf("Kanayan yere temiz bir bezle bastırın.", "Yaralıyı mecbur kalmadıkça hareket ettirmeyin.",
            "Yerinizi değiştirirseniz yeni bir mesaj gönderin.")
        HelpCode.YARDIM -> listOf("Güvenli bir yerdeyseniz orada bekleyin.", "Yerinizi değiştirirseniz yeni bir mesaj gönderin.", "Telefonun pilini koruyun.")
        HelpCode.SU -> listOf("Ekip ihtiyacınızı gördü.", "Yerinizi değiştirirseniz yeni bir mesaj gönderin.")
        HelpCode.GUVENDE -> listOf("Ekip güvende olduğunuzu gördü. Teşekkürler.", "Durumunuz değişirse yeni bir mesaj gönderin.")
        HelpCode.DIGER -> listOf("Yerinizi değiştirirseniz yeni bir mesaj gönderin.")
    }
}
