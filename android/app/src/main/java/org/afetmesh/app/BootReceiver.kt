package org.afetmesh.app

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/**
 * Telefon yeniden başladığında ya da uygulama güncellendiğinde, gönderilmeyi bekleyen
 * mesaj varsa gönderim servisini kendiliğinden başlatır. Kullanıcının uygulamayı
 * açmasına gerek kalmaz (enkaz altındaki kişi telefonu yeniden başlatmış olabilir).
 */
class BootReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) {
        when (intent.action) {
            Intent.ACTION_BOOT_COMPLETED, Intent.ACTION_MY_PACKAGE_REPLACED -> {
                Profile.init(ctx)
                Outbox.init(ctx)
                SenderService.start(ctx)
            }
        }
    }
}
