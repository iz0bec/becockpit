# Schema elettrico

> La parte della X1201 viene dalla documentazione del produttore e **non è ancora stata provata** in questo progetto. Fai controllare il montaggio a una persona qualificata prima dell'uso.

![Schema elettrico completo](img/schema-elettrico.svg)

## Come passa la corrente
1. L'alimentatore da **5 V 5 A** entra dalla presa USB-C sul retro del case.
2. La presa porta la corrente alla USB-C della X1201.
3. La X1201 carica le celle e alimenta il Raspberry con i suoi **contatti a molla**, da sotto. Non servono fili tra le due schede.
4. Se manca la corrente, la X1201 continua con le celle.

**Non collegare mai niente alla USB-C del Raspberry**: la corrente arriva già dalla X1201.

## I connettori della X1201
| Connettore | Che cosa ci va |
|---|---|
| USB-C | il cavo che viene dalla presa del case |
| Pulsante esterno, XH2.54 a 2 pin | il pulsante S7 |
| 5 V IN, XH2.54 a 2 pin | **niente** |
| 5 V OUT, tre XH2.54 a 2 pin | **niente** |
| Portabatterie | due celle 18650 |

**Attenzione alle spine uguali.** Il connettore del pulsante e quelli da 5 V sono dello stesso tipo. Se il pulsante finisce su una presa da 5 V, premendolo la mette in corto. Leggi la scritta accanto al connettore e segui il controllo con il tester nel passo 11 del [montaggio](MONTAGGIO.md).

## I piedini usati
| Piedino | GPIO | A che cosa serve | Chi lo usa |
|---|---|---|---|
| 1 | 3,3 V | + del modulo KY-040, se usato | manopola |
| 3, 5 | 2, 3 | livello delle batterie (I2C, indirizzo 0x36) | X1201 |
| 4, 6 | 5 V, GND | alimentazione del display, solo se ha il cavetto a 2 fili | display |
| 11, 13, 15 | 17, 27, 22 | tasti 1, 2, 3 | pulsantiera |
| 16, 18, 22 | 23, 24, 25 | tasti 4, 5, 6 | pulsantiera |
| 29, 33, 37 | 5, 13, 26 | manopola: A, B, pressione | pulsantiera |
| 31 | 6 | presenza della corrente: alto = c'è, basso = manca | X1201 |
| 36 | 16 | carica delle celle: basso = attiva, alto = ferma | X1201 |
| 39 | GND | massa comune | tasti e manopola |

Nessun piedino è usato due volte. **Lascia liberi 3, 5, 31 e 36.** Oggi BeCockpit non legge ancora il livello delle batterie.

## Tasti e manopola da vicino
![Collegamento dei tasti e della manopola](img/schema-collegamenti.svg)

## Il display
Il cavo piatto va dalla presa DSI a 22 pin del Raspberry a quella a 15 pin del display. Si inserisce a Raspberry spento, senza piegarlo a spigolo.

Alcuni display da 7 pollici hanno anche un cavetto a 2 fili per i 5 V. Se il tuo ce l'ha, va ai piedini 4 (5 V) e 6 (GND). **Controlla + e − sulla scheda del display**: i colori dei fili non bastano. Se con il solo cavo piatto si accende, il cavetto non serve.

## Le batterie
- Due celle **18650 non protette**, a testa piatta, nuove, uguali e della stessa marca.
- La scheda le usa **in parallelo**. Mai in serie, mai una al contrario, mai una vecchia e una nuova.
- Inseriscile **prima** di collegare l'alimentatore.
- Una cella ammaccata, gonfia o in corto può incendiarsi: non usarla.
- Non lasciare la pulsantiera in carica senza sorveglianza finché il montaggio non è stato controllato.

## Impostare il Raspberry per la X1201
Geekworm indica due impostazioni, da fare una volta sola. Sul Raspberry:

    sudo rpi-eeprom-config -e

Scrivi o correggi queste righe, salva e riavvia:

    POWER_OFF_ON_HALT=1
    PSU_MAX_CURRENT=5000

La prima toglie corrente quando spegni il Raspberry. La seconda gli dice che può contare su 5 A: **non** aumenta la potenza dell'alimentatore, che deve darli davvero. Non cambiare le altre righe.

## Controlli prima di accendere
1. Senza celle e senza alimentatore, con il tester: nessun contatto tra 5 V (piedino 2) e massa (piedino 6).
2. Nessun contatto tra 5 V e i piedini dei tasti.
3. Ogni tasto, premuto, unisce il suo piedino alla massa; rilasciato, no.
4. Pulsante S7 nel connettore giusto.
5. Celle con + e − come stampato sulla scheda.

Fonti: [X1201](https://wiki.geekworm.com/X1201) e [X1201 Hardware](https://wiki.geekworm.com/X1201_Hardware) di Geekworm, lette il 01/01/2027. Se la scheda che ricevi è diversa, vale la sua documentazione.
