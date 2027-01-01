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
- Due celle **18650 non protette**, a testa piatta, nuove, uguali e della stessa marca. Geekworm consiglia EVE INR18650-35V (3.500 mAh) e Panasonic NCR18650B (3.350 mAh). Comprale da un negozio specializzato: le 18650 false sono frequenti.
- La scheda le usa **in parallelo**. Mai in serie, mai una al contrario, mai una vecchia e una nuova.
- Inseriscile **prima** di collegare l'alimentatore.
- Una cella ammaccata, gonfia o in corto può incendiarsi: non usarla.
- Non lasciare la pulsantiera in carica senza sorveglianza finché il montaggio non è stato controllato.

## Altre batterie: LiPo o LiFePO4 da 10.000 mAh
**Il progetto usa due 18650 con la X1201: è la scelta consigliata.** Quello che segue serve solo a chi vuole una batteria diversa.

**I nomi si somigliano, ma non sono intercambiabili.** Conta la tensione a cui la scheda finisce la carica.

| Batteria | Tensione nominale | Fine carica | Con X1201 | Con X1203 |
|---|---|---|---|---|
| Due 18650 Li-ion | 3,7 V | 4,2 V | **sì** | con un portabatterie in parallelo |
| LiPo a una cella (1S), 10.000 mAh | 3,7 V | 4,2 V | no: non ha la presa | **possibile, da confermare** |
| LiFePO4 a una cella | 3,2 V | 3,65 V | **MAI** | **MAI** |
| Batterie a 2 o più celle in serie (7,4 V, 12,8 V...) | oltre 6 V | – | **MAI** | **MAI** |

**Perché mai una LiFePO4?** Queste schede caricano fino a 4,23 V, molto oltre i suoi 3,65 V: la batteria si rovina e può diventare pericolosa.

### LiPo da 10.000 mAh, con la X1203
La Geekworm X1203 prende il posto della X1201. Si monta allo stesso modo sotto il Raspberry, usa gli stessi piedini e dà 5,1 V fino a 5 A. Invece del portabatterie ha due prese XH2.54 per una batteria esterna da 3,7 V. **Nessuno l'ha ancora provata in questo progetto.**

Prima di comprare la batteria:
- **Chiedi conferma a Geekworm.** La documentazione parla di batterie al litio da 3,7 V, ma non nomina le LiPo a sacchetto. Sconsiglia le 18650 con circuito di protezione, mentre molte LiPo ne hanno uno.
- **Dal venditore della batteria:** una sola cella (1S), carica fino a 4,23 V e 3,2 A ammessa, scarica continua di almeno 10 A, cavi e spina adatti a quella corrente.
- **Non prenderla piccola.** La scheda carica fino a 3,2 A, e molte LiPo accettano al massimo metà della loro capacità: 3.000 mAh vuol dire 1,5 A. Una cella da 3.000 mAh, come la 755060, **non va bene**. Con quel limite servono almeno 6.400 mAh.
- **I mAh non bastano.** Diverse LiPo da 10.000 mAh ammettono solo 2-3 A in carica e 3-4 A in scarica: **non vanno bene**. Senza questi due dati scritti, non comprarla.
- **Controlla + e − con il tester.** I colori dei fili delle batterie non sono uguali per tutti.
- **Misura lo spazio.** Il case è disegnato per due 18650. Una LiPo da 10.000 mAh è di solito più larga: probabilmente serve una modifica del case.
- Fissala senza schiacciarla, lontano da viti, spigoli e dissipatore. Lascia spazio, perché con il tempo può gonfiarsi. Se si gonfia, non usarla più.
- Tra le prese XH2.54 ce n'è anche una per il pulsante: la spina è uguale, controlla la scritta.

Con 10.000 mAh l'energia è circa il 40% in più di due 18650 da 3.500 mAh.

### LiFePO4
Serve una scheda fatta apposta, che carichi a 3,65 V e dia 5 V 5 A. Il 01/01/2027 **non ne abbiamo trovata una per il Raspberry Pi 5**. Non adattare la X1201 o la X1203.

### La strada più semplice: un power bank
Un power bank con un'uscita USB-C che dia davvero **5 V 5 A** ha già carica e protezioni, qualunque batteria contenga. Si usa **senza** X1201 e X1203, collegato alla USB-C del Raspberry. Molti si fermano a 5 V 3 A: il Raspberry può avere cali di tensione. Lascialo fuori dal case.

Fonti: [X1203](https://wiki.geekworm.com/X1203) e [X1203 Hardware](https://wiki.geekworm.com/X1203_Hardware) di Geekworm, lette il 01/01/2027.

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
