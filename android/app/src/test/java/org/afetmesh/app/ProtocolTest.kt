package org.afetmesh.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ProtocolTest {
    @Test fun notTemizlenirVe24BaytaKisaltilir() {
        assertEquals("2. kat  mavi bina", Protocol.cleanNote("2. kat, mavi bina"))
        val uzun = Protocol.cleanNote("şşşşşşşşşşşşşşşşşşşş")      // her ş 2 bayt
        assertTrue(Protocol.noteBytes(uzun) <= Protocol.NOTE_MAX_BYTES)
        assertEquals(12, uzun.length)
        assertEquals("a b", Protocol.cleanNote(" a\$b* "))
    }

    @Test fun formGovdesiPortalAlanlariyla() {
        val b = Protocol.formBody(4, 3, "kat 2", 39.940912, 32.8205)
        assertEquals("kod=4&kisi=3&not=kat+2&lat=39.940912&lon=32.820500", b)
        assertEquals("kod=1&kisi=255&not=", Protocol.formBody(1, 999, "", null, null))
    }

    @Test fun gonderCevabi() {
        val ok = Protocol.parseSend(200, "{\"ok\":true,\"seq\":17}")
        assertTrue(ok.ok); assertEquals(17, ok.seq)
        val err = Protocol.parseSend(429, "{\"ok\":false,\"hata\":\"Biraz bekleyin: yeni mesaj için 30 sn dolmadı\"}")
        assertFalse(err.ok); assertEquals("Biraz bekleyin: yeni mesaj için 30 sn dolmadı", err.error)
    }

    @Test fun durumVeYol() {
        assertEquals(2, Protocol.parseStatus("{\"durum\":2}"))
        assertNull(Protocol.parseStatus("bozuk"))
        assertEquals(true to false, Protocol.parseRoute("{\"stm\":1,\"yol\":0,\"bekleyen\":0}"))
    }

    @Test fun kodlarPortalIleAyni() {
        assertEquals(listOf(4, 3, 2, 5, 1, 6), HelpCode.entries.map { it.code })
        assertEquals(setOf(2, 3, 4), HelpCode.entries.filter { it.urgent }.map { it.code }.toSet())
    }
}
