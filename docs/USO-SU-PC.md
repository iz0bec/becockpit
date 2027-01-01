# BeCockpit su un PC, con ESP32

BeCockpit nasce per il Mac. Può comandare anche un PC, ma **con meno funzioni**: sul PC non c'è un'app. Al suo posto si usa una piccola scheda ESP32, che il computer vede come una normale tastiera.

> **Con Windows non è mai stato provato.** La scheda S3 è stata provata dal vero solo attaccata a un Mac, con un tasto di prova. Quello che segue viene dal codice del programma.

## Che cosa funziona e che cosa no
| Funzione | Mac con l'app | PC con ESP32 |
|---|---|---|
| Scorciatoie | sì | dipende dal profilo: vedi sotto |
| Testo | sì | sì |
| Macro | sì | sì, ma senza aprire programmi |
| esc e F1–F12 | sì | sì |
| Volume, muto, play | sì | sì, con i tasti |
| Cursore del volume con il livello vero | sì | **no** |
| Luminosità | sì | dipende dal computer: spesso no sui monitor esterni |
| Icone, touch bar, copie di sicurezza | sì | sì |
| Sapere quale programma è davanti | sì | **no** |
| "Passa a …" e controllo prima di inviare | sì | **no** |
| Aprire i programmi | sì | **no** |
| Pagine speciali di Blender, Logic Pro e Wirecast | sì | **no** |
| OBS | via rete | via rete, senza passare dalla scheda |

**Attenzione:** sul PC BeCockpit non sa quale programma è davanti. I tasti arrivano alla finestra attiva, qualunque sia: controllala prima di toccare.

## Quali profili vanno bene su Windows
**Non devi ricordarlo tu: lo mostra la pulsantiera.** In ☰ e nel configuratore ogni profilo ha la sua etichetta:

| Etichetta | Che cosa vuol dire |
|---|---|
| **Mac e PC** | ha le scorciatoie per Windows |
| **PC da provare** | le scorciatoie sono solo convertite: `cmd` diventa `ctrl` |
| **PC in parte** | alcuni tasti funzionano, gli altri no |
| **solo Mac** | sul PC non funziona |

Quando comandi il PC, i tasti che non funzionano sono **spenti**, con la scritta "solo Mac". Se li tocchi non parte nulla.

![Spotify mentre si comanda un PC: i tasti che non funzionano sono spenti](img/pc-tasti-spenti.png)

In ☰ le etichette compaiono solo se hai impostato più di un computer. Le calcola il programma dai tasti, quindi si aggiornano quando salvi un profilo. "Mac e PC" dice che le scorciatoie ci sono, non che siano già state provate su Windows.

| Profilo | Su Windows |
|---|---|
| Photoshop, Illustrator, InDesign, DaVinci Resolve, Blender, Bambu Studio | scorciatoie Windows già scritte, da provare |
| Wirecast | scorciatoie già scritte, ma vanno prima assegnate dentro Wirecast |
| OBS | comandi via rete: nelle impostazioni scrivi l'indirizzo del PC |
| Base (copia, incolla, annulla, salva, cerca) | `cmd` diventa `ctrl` |
| I profili che crei tu | `cmd` diventa `ctrl` |
| Word, Excel, PowerPoint | **in parte**: solo i tasti uguali in Office italiano e inglese. Il grassetto, per esempio, cambia con la lingua |
| Spotify | solo musica e volume |
| Browser, VLC, Zoom, Google Meet, StreamYard, Kodi | **no**: manca la versione Windows delle scorciatoie |
| Final Cut Pro, Logic Pro, Finder e gli altri programmi solo per Mac | **no** |

Copia, incolla, annulla, salva e cerca funzionano in tutti i profili. Le scorciatoie che usano `cmd` e `ctrl` insieme non hanno una versione Windows.

**Per un programma che manca:** crea un profilo nuovo per il PC e scrivi le scorciatoie come su Windows, per esempio `ctrl+t`, `alt+left` o `win+d`. Passano così come sono.

## Quale ESP32?
| | **ESP32-S3 mini** (consigliata) | ESP32-C3 mini |
|---|---|---|
| Si comporta come | tastiera USB | tastiera Bluetooth |
| Dove si attacca | alla USB del PC | alla USB del Raspberry |
| Come riceve i comandi | Wi-Fi a 2,4 GHz | dal Raspberry, via USB |
| Funziona senza Raspberry (Docker) | sì | **no** |
| Che cosa serve al PC | una porta USB | il Bluetooth |
| Da installare sul PC | nulla | nulla, solo l'abbinamento |
| Provata | su un Mac, con una S3 da 16 MB | su un Mac |

Il C3 non può fare da tastiera USB: se vuoi la chiavetta, serve la S3.

## Preparare la S3 mini
**Quale comprare:** una scheda con chip ESP32-S3 e la sua porta USB collegata direttamente al chip. Se le porte sono due, usa quella chiamata "USB" e non "UART" o "COM". Il cavo deve portare anche i dati.

1. Installa Arduino IDE e, dal gestore delle schede, il pacchetto "esp32" di Espressif.
2. In `software/firmware/becockpit_s3/` copia `secrets.example.h` in `secrets.h`. Scrivi lì nome e password del Wi-Fi e il token del server.
3. Collega la scheda tenendo premuto BOOT.
4. Su Mac esegui `software/firmware/compila.sh s3 PORTA`. `PORTA` è il nome della scheda, per esempio `/dev/cu.usbmodem101`. Su Windows usa Arduino IDE: scheda "ESP32S3 Dev Module", **USB Mode: USB-OTG (TinyUSB)**, **USB CDC On Boot: Enabled**.
5. Premi RESET.
6. Stacca la scheda e attaccala al PC da comandare.

**Non pubblicare mai `secrets.h`.** Password del Wi-Fi e token restano anche dentro la scheda: se la perdi, cambiali.

La chiavetta LilyGO T-Dongle-S3 usa lo stesso programma e mostra lo stato su un piccolo schermo. Si carica con `compila.sh dongle PORTA`. **Mai provata.**

## Collegarla alla pulsantiera
Nel configuratore apri le impostazioni, cerca **Computer da comandare** e tocca **➕ Aggiungi un computer**:

1. Scrivi il nome. Come si collega: **Con chiavetta S3 (Wi-Fi)**.
2. Sistema: **Windows**. Tastiera: la stessa impostata sul PC.
3. Indirizzo: `becockpit-s3.local`. Se il server è in Docker, o se non risponde, scrivi l'indirizzo IP della scheda: lo trovi nel router.
4. Salva. Accanto a ☰ compare il pulsante per [scegliere quale computer comandare](MANUALE-USO.md#12-più-computer).

**Più PC?** Serve una scheda per ognuno, con un nome diverso. Prima di caricare il programma scrivi in `secrets.h`, per esempio, `#define DEVICE_NAME "becockpit-ufficio"`: l'indirizzo diventa `becockpit-ufficio.local`. **Mai provato con più schede vere.**

Prova prima su un documento vuoto.

**Solo un PC, senza Mac?** In teoria basta la S3: il server può girare su un Raspberry o in Docker sul PC stesso. **Non è mai stato provato.** L'app e il configuratore a pulsantiera spenta restano solo per Mac.

## Preparare il C3 mini
Serve il Raspberry.

1. Carica il programma con `software/firmware/compila.sh c3 PORTA`. Qui `secrets.h` non serve.
2. Attacca la scheda a una USB del Raspberry.
3. In **Computer da comandare** aggiungi un computer, scegli **Con tastiera Bluetooth C3** e salva. Il C3 ne comanda uno solo.
4. Abbinala al computer dal configuratore, nella parte "Tastiera Bluetooth C3".

## Se qualcosa non va
| Problema | Che cosa controllare |
|---|---|
| Il PC non vede la scheda | il cavo porta i dati? È la porta USB giusta? Hai premuto RESET? |
| "non collegato" sulla pulsantiera | Wi-Fi a 2,4 GHz, stessa rete, indirizzo IP |
| "firma" o token rifiutato | il token in `secrets.h` è quello del server? Poi ricarica la scheda |
| Escono simboli sbagliati | tastiera scelta nelle impostazioni e sul PC |
| I tasti vanno nel posto sbagliato | qual è la finestra attiva sul PC? |
| La pulsantiera passa da sola all'altro computer | quello in uso non risponde da 10 secondi |

## Sicurezza
I comandi alla S3 sono firmati, quindi senza token nessuno può inviare tasti. Però **non sono cifrati**: non usare la pulsantiera per scrivere password. Usala solo sulla rete di casa o dello studio.
