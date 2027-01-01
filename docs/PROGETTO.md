# Progetto

## Architettura scelta
    Display 7" + Raspberry Pi 5  --WiFi-->  ESP32-S3 mini nel PC  --USB HID-->  PC
             |
             +--WiFi/LAN-->  OBS (obs-websocket)
- Raspberry Pi 5: pulsantiera web a tutto schermo, configuratore, profili, libreria scorciatoie.
- ESP32-S3 mini: riceve i comandi via WiFi e li invia come tastiera USB. Nulla da installare sul PC.
- Telefono/tablet: possono aprire la stessa pagina.
- Display: Luckfox DHX 7" DSI 800x480 (**non ancora visto funzionare** in questo progetto: finora si è usato uno schermo HDMI con tocco USB). Disponibile anche un ESP32-S3 N16R8 di scorta.
- La microSD può essere sostituita per usare il Pi con Batocera.

## Requisiti software
- Griglia 5x3 sul display, con un tasto fisso per i profili: tocco breve = scelta profilo, pressione lunga (~1 s) = configurazione.
- Configurazione semplice: profili, icone, colori, azioni da libreria, nuove scorciatoie.
- Libreria scorciatoie dei programmi comuni; OBS e Wirecast.
- 6 tasti fisici e un rotary con pressione (funzioni da definire).
- Accesso alla pagina protetto (PIN).

## Da chiarire
- PC comandato: il software parte con Mac e tastiera italiana (il computer collegato è un Mac); non confermato dall'utente. Windows si sceglie nelle impostazioni.

## Ordine dei lavori
1. S3 mini che invia una scorciatoia ricevuta via WiFi.
2. Pulsantiera con 6 tasti sul display.
3. Griglia 5x3, profili, configuratore.
4. Libreria, OBS, Wirecast.
5. Avvio automatico.

## Collegamenti GPIO (come nei passi di montaggio)
| Comando | GPIO | Pin fisico |
|---|---|---|
| Tasti 1-6 | 17, 27, 22, 23, 24, 25 | 11, 13, 15, 16, 18, 22 |
| Rotary A / B / pressione | 5 / 13 / 26 | 29 / 33 / 37 |
| Comune | GND | 39 |

Modulo KY-040: il + va a 3,3 V. La X1201 usa GPIO 2, 3, 6 e 16 (wiki Geekworm, letto il 01/01/2027): nessun conflitto. Schema completo: `docs/SCHEMA-ELETTRICO.md`.
Pulsante di accensione: momentaneo, al connettore pulsante esterno della X1201.

## Case
File di stampa: `export/` (3MF e STL), vedi `docs/STAMPA.md`.
274 x 148 mm, alto da 30 a 71,5 mm, schermo inclinato di 20°. Raffreddamento solo passivo (temperature non stimate).
Le celle si cambiano togliendo il fondo (non c'è uno sportello dedicato).

## Quote da verificare prima di stampare
- Spessore del bordo display (`disp_t`, ipotesi 4 mm)
- Foro e interasse viti della presa USB-C a pannello (10 x 4,8 mm, 17 mm)
- Prolunga microSD (da acquistare)
- Altezza del Pi (`pi_top` 14,7 mm) e sotto la X1201 (`gap` 4 mm), disposizione scheda e celle
- Posizione della USB-C sulla X1201: se guarda la parete posteriore restano solo circa 2 mm e il case va modificato

## Punti dal controllo di sicurezza
- Piedini: ora sono in lista acquisti e nei passi (6, sporgenza almeno 4 mm oltre l'incavo), per non chiudere le asole d'aria del fondo. Temperature ancora **non misurate**.

Ancora aperti (non risolti):
- Posizione della USB-C sulla X1201 sconosciuta; nel modello la scheda sta a 2,8 / 2,4 mm dalle pareti.
- I 4 mm sotto la scheda sono un'ipotesi.
- Le asole sul piano posteriore, sopra il Pi, lasciano entrare liquidi e graffette.
- Il PETG non è autoestinguente.

Il controllo può non aver visto tutto: far controllare il progetto a una persona qualificata prima dell'uso.

## Punti deboli noti
- Un fermo del display (clamp0) ha il cacciavite parzialmente ostacolato da una colonnina.
- Sotto le viti M2,5 del Pi restano circa 0,8 mm di materiale.
- Incastri (snap e pressione) non verificati.
