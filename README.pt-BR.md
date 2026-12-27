# BLE9908

[English](README.md)

Leia o medidor de qualidade da água **YINMIK BLE-9908** com um **ESP32**, por Bluetooth e sem o
aplicativo do fabricante. São duas bibliotecas com os mesmos recursos: **Arduino** e **MicroPython**.

- pH, EC, TDS e temperatura, cerca de uma vez por segundo
- liga e desliga a luz do visor
- reconecta sozinha, com pausas cada vez maiores enquanto o medidor está fora
- há vários medidores por perto? escolha um pelo endereço

## Arduino

Precisa do [pacote esp32](https://github.com/espressif/arduino-esp32) e da
[NimBLE-Arduino](https://github.com/h2zero/NimBLE-Arduino) 2.x. Baixe este repositório em ZIP e use
*Sketch > Incluir Biblioteca > Adicionar biblioteca .ZIP*.

```cpp
#include <BLE9908.h>

BLE9908 meter;

void setup() {
  Serial.begin(115200);
  meter.begin();
}

void loop() {
  if (meter.update()) {
    const BLE9908Reading &r = meter.reading();
    Serial.printf("pH %.2f, EC %.3f mS/cm\n", r.ph, r.ec);
  }
}
```

## MicroPython

Copie a pasta `micropython/ble9908` para a placa:

```sh
mpremote cp -r micropython/ble9908 :
```

```python
import time
from ble9908 import BLE9908

meter = BLE9908()
while True:
    if meter.update():
        print(meter.reading.ph, meter.reading.ec)
    time.sleep_ms(20)
```

Num programa que só precisa de um valor, `meter.read()` espera uma leitura.

## Antes de começar

1. Segure ON/OFF no medidor até aparecer o símbolo do Bluetooth.
2. Feche o aplicativo YINMIK. O medidor aceita uma conexão por vez.

## Referência

| Arduino | MicroPython | O que faz |
|---|---|---|
| `BLE9908(intervalMs, address)` | `BLE9908(address, interval_ms)` | Pausa entre leituras e, se quiser, qual medidor usar |
| `begin()` | não precisa | Liga o Bluetooth |
| `update()` | `update()` | Faz o trabalho; verdadeiro quando chega uma leitura nova. Chame sempre |
| não tem | `read(timeout_ms)` | Espera uma leitura; `None` se o prazo acabar |
| `reading()`, `hasReading()` | `reading` | Última leitura boa (`None` no MicroPython se ainda não houve) |
| `ageMs()` | `age_ms()` | Idade da última leitura |
| `connected()`, `status()` | `connected()`, `status` | Situação da conexão |
| `setLight(on)` | `set_light(on)` | Luz do visor |
| `hold()` | `hold()` | Comando hold (experimental) |
| `setClock(...)` | `set_clock(...)` | Data e hora do medidor (experimental) |
| `send(command)` | `send(command)` | Envia qualquer outro comando |
| `end()` | `close()` | Desconecta e desliga o Bluetooth |

| Leitura | Arduino | MicroPython |
|---|---|---|
| pH | `ph` (`NAN` fora da água) | `ph` (`None` fora da água) |
| EC em mS/cm | `ec` | `ec` |
| TDS em ppm | `tds` | `tds` |
| Temperatura em °C | `temperature` | `temperature` |
| Luz do visor | `light` | `light` |
| Sonda na água | `inWater` | `in_water` |
| Bateria em porcentagem | `battery` | `battery` |
| Visor em hold | `hold` | `hold` |

No MicroPython, `update()` nunca trava. No Arduino, procurar e conectar pode travar por até uns 15
segundos; depois disso, `update()` é rápido.

## O que já foi testado

| | Situação |
|---|---|
| Biblioteca Arduino | Compila para o ESP32 (pacote 3.3.13, NimBLE-Arduino 2.3.6); ainda não rodou numa placa |
| Biblioteca MicroPython | Roda num ESP32 com um BLE-9908 real: leituras, luz acesa e apagada, reconexão |
| Hold, relógio, pedido de dados, porcentagem da bateria, troca automática de unidade | Achados no aplicativo oficial; ainda não confirmados num medidor real |

Relatos com outros medidores e placas são bem-vindos.

## Problemas comuns

- **Medidor não encontrado:** veja se o símbolo do Bluetooth está no visor e feche o aplicativo do
  celular.
- **O medidor desliga sozinho:** não se conhece um comando que impeça isso.
- **MicroPython, `OSError` ao ligar o Bluetooth:** falta memória na placa. Importe a biblioteca logo
  no início ou compile os arquivos antes com `mpy-cross`.
- **pH vazio com EC zero:** a sonda está fora da água, e nesse caso o medidor manda um pH sem
  sentido.
- **ESP32-S2 e ESP8266** não têm Bluetooth LE e não servem.

Não dependa de um único sensor para dosagem automática. Calibre o medidor com frequência.

## Protocolo

Veja [docs/PROTOCOL.md](docs/PROTOCOL.md) (em inglês).

## Créditos e licença

[MIT](LICENSE). O embaralhamento usado por esta família de medidores está documentado em
[jdeath/BLE-YC01](https://github.com/jdeath/BLE-YC01) e seus colaboradores.

Projeto independente, feito para interoperabilidade, sem ligação com a YINMIK nem aprovação dela.
Não contém código do aplicativo oficial. Os nomes dos produtos pertencem aos seus donos.
