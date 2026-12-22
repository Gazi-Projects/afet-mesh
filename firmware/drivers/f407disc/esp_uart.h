#ifndef ESP_UART_H
#define ESP_UART_H

#include <stddef.h>
#include <stdint.h>

/* ESP8266 bağlantısı: USART3, PD8 = TX (-> ESP8266 RX), PD9 = RX (<- ESP8266 TX), 9600 baud 8N1, 3,3 V.
 * TX <-> RX çapraz ve ortak GND; ESP8266'yı kartın 3V pininden BESLEMEYİN (kendi USB'sinden beslenir). */
#define ESP_UART_BAUD 9600u

void esp_uart_init(void);
void esp_uart_write(const uint8_t *data, size_t len);
int esp_uart_read_byte(void); /* alınan bayt veya -1 */
uint32_t esp_uart_overruns(void);

#endif
