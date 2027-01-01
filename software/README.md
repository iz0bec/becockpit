# Software BeCockpit

Note tecniche. Per iniziare: [manuale di installazione](../docs/MANUALE-INSTALLAZIONE.md) e [manuale d'uso](../docs/MANUALE-USO.md).

    server/    server e pulsantiera web (Raspberry Pi 5, Python + aiohttp)
    firmware/  becockpit_s3: tastiera USB comandata via WiFi; becockpit_c3: tastiera Bluetooth
    app/       app per Mac: riceve gli stessi comandi della S3 e preme i tasti
    tests/     python3 -m unittest discover -s software/tests

## 1. Raspberry
Copiare la cartella `software/` sul Pi, poi:

    cd software && ./install.sh

Lo script stampa PIN (per telefono/tablet) e token (per la S3). Riavviare il Pi per l'avvio a tutto schermo.

## Senza Raspberry: Docker
`docker compose up -d` in questa cartella (`Dockerfile`, `compose.yaml`; dati nel volume `dati`, utente non privilegiato). `BECOCKPIT_MAC` = indirizzo dell'app al primo avvio, `BECOCKPIT_NAMES` = nomi accettati oltre agli indirizzi IP, `BECOCKPIT_PORT` = porta (il configuratore nell'app usa la 8080). Il traffico arriva dal gateway di Docker, mai da `localhost`: serve sempre il PIN o il collegamento firmato dell'app. Provato con Colima il 01/01/2027.

## 2. S3 mini
Che cosa funziona su un PC e guida passo passo: [docs/USO-SU-PC.md](../docs/USO-SU-PC.md).

1. Arduino IDE con il pacchetto schede "esp32" di Espressif (2.0.9 o 3.x).
2. In `firmware/becockpit_s3/`: copiare `secrets.example.h` in `secrets.h` e inserire WiFi e token (il token anche con `../aggiorna-token.sh`).
3. Scheda "ESP32S3 Dev Module", **USB Mode: USB-OTG (TinyUSB)**, **USB CDC On Boot: Enabled**.
4. Caricare. Se la porta non compare: tenere BOOT, premere RESET, rilasciare BOOT.
5. Collegare la S3 al PC da comandare.

Da riga di comando, al posto dei punti 3 e 4: `firmware/compila.sh s3 /dev/cu.usbmodem...`

**Chiavetta LilyGO T-Dongle-S3:** stesso firmware, con schermo e luce che mostrano lo stato (Cerco Wi-Fi, In attesa,
Token errato, Pronto). Serve la libreria "Adafruit GFX Library". Inserirla tenendo premuto BOOT, poi
`firmware/compila.sh dongle /dev/cu.usbmodem...`; alla fine staccarla e reinserirla senza premere BOOT. Mai provata.

La S3 usa solo WiFi a 2,4 GHz. Se `becockpit-s3.local` non risponde, mettere nelle impostazioni il suo indirizzo IP.

## App per Mac (al posto della S3)
Versione pronta nella pagina Releases; la crea `app/distribuisci.sh` (chip Apple e Intel, firma locale, controllo dei dati personali).
1. `app/build.sh` crea `app/build/BeCockpit.app`. Per non perdere il permesso a ogni ricompilazione, firmarla con un
   certificato: la prima volta `SIGN_ID="nome o codice del certificato" app/build.sh` (resta memorizzato in `app/build/`).
2. Aprirla, concedere il permesso Accessibilità e impostare il token stampato da `install.sh`.
3. Nelle impostazioni della pulsantiera indicare come indirizzo della S3 quello mostrato dall'app.

Funziona solo dopo l'accesso dell'utente. "OK" significa tasto consegnato a macOS, non ricevuto dal programma.

## 3. Uso
- Tasto ☰: tocco breve = profili; pressione di 1 secondo = configurazione.
- Dock in basso: ☰ con il profilo, le pagine del programma e, a destra, "Passa a …". Ogni profilo ha fino a 6 pagine da 15 tasti, modificabili nel configuratore; una pagina può dare funzioni proprie ai tasti fisici e al rotary.
- OBS: pagine Scene, Diretta e Mixer. Se le scene non ci stanno si sfogliano con ‹ 1/3 ›.
- Barra: touch bar (`web/touchbar.js`) o dock, impostazione `bar_style`. Tasti rapidi `b1`–`b16` nei profili; se vuoti si vedono `k1`–`k5`. Volume letto e impostato dall'app (`app/volume.swift`, comando `U`).
- Macro (`web/macro.js`, `play_macro` in `server/app.py`): massimo 30 passi; si ferma con qualsiasi tasto o se cambia il programma davanti.
- Icone personali (`web/myicons.js`): PNG in `data/icons/`, riferimento `png:codice`; viaggiano nei file esportati, non nelle copie automatiche.
- 📌 nell'elenco dei profili (☰) mette un profilo tra i primi (massimo 8). Gli altri sono in ordine alfabetico.
- Programma attivo (solo con l'app per Mac): se il programma del profilo non è in primo piano, ☰ diventa arancione e i tasti dello schermo chiedono se aprirlo invece di partire. ☰ apre sempre l'elenco dei profili, con "Apri …" come prima voce.
- "Passa a …", sempre in basso a destra, compare quando sul Mac passi a un programma che ha un profilo. Il profilo non cambia mai da solo.
- Profilo OBS: gli spazi liberi mostrano da soli le scene, nell'ordine di OBS; si aggiornano se le aggiungi, rinomini o elimini. In modalità Studio: bordo rosso = in onda, verde = anteprima; il tocco su una scena la mette in anteprima e "Manda in onda" fa il passaggio. Le miniature (in onda ogni secondo, anteprima ogni due) si spengono nelle impostazioni. Un audio muto è rosso con scritto "MUTO". La diretta chiede sempre conferma, la registrazione no.
- Mixer (profilo OBS): uno slider per ogni audio, da silenzio a 0 dB, e in modalità Studio la dissolvenza a mano. Il rotary è il doppione fisico dello slider toccato per ultimo (bordo azzurro): girare = regola, premere = muto o "Manda in onda". Chiuso il mixer, torna alle funzioni del profilo. "Volume su/giù" si può assegnare anche a rotary e tasti dal configuratore.
- Logic: pagine Mixer, Trasporto e Traccia con i valori veri. L'app per Mac si presenta come superficie **Mackie Control** (porte MIDI virtuali "BeCockpit"). Logic di solito la riconosce da solo; altrimenti: Superfici di controllo → Configurazione superfici di controllo… → Nuovo → Installa → Mackie Control, poi porta di uscita e di ingresso "BeCockpit". Rotelle: trascinare a destra o in su per aumentare, a sinistra o in giù per diminuire, oppure usare − e + (tenuti premuti continuano). "Centra"/"Premi" è un tasto a parte: un tocco sulla rotella non cambia nulla.
- Se davanti sul Mac c'è un programma senza profilo, nella dock appare "＋ Profilo per …": dopo un sì crea un profilo con i comandi comuni, già collegato a quel programma. "Mai per questa app" non lo chiede più.
- Wirecast (solo Mac): la pagina Regia mostra le inquadrature del documento aperto, livello per livello. La prima volta macOS chiede il permesso di controllare Wirecast. `python3 wirecast/crea_podcast.py` crea un progetto podcast di partenza.
- Bluetooth: se la rete manca, i comandi passano da soli via Bluetooth (sotto ☰ appare "via Bluetooth"). Serve il permesso Bluetooth per l'app sul Mac e un primo collegamento via rete. Ogni Mac si abbina con **Abbina Bluetooth** nelle impostazioni, o con `becockpit bluetooth abbina` (`server/abbina.py`), confrontando il numero. Si sceglie nelle impostazioni: automatico, solo rete, solo Bluetooth.
- Copie di sicurezza (configuratore): una copia dei profili prima di ogni modifica, ultime 30, in `data/backup/`. Si possono ripristinare, scaricare in un file (tutti o uno solo) e caricare. Il file non contiene PIN, token o password delle impostazioni, ma contiene i testi scritti nei tasti. Se `profiles.json` si rovina, il server riparte dalla copia più recente.
- Configuratore nell'app per Mac (icona in alto > "Profili…"): stesse schermate, anche a Raspberry spento. Si salva sul Mac e poi "Invia al Raspberry"; se i profili sono cambiati da entrambe le parti si sceglie quali tenere. Copie automatiche sul Mac in `~/Library/Application Support/BeCockpit/Profili/copie` (ultime 30). La prima volta serve il Raspberry acceso. Le impostazioni restano nel browser o sul display.
- L'app resta in ascolto anche a finestra chiusa: si riapre dall'icona nel Dock o da quella a sei tasti nella barra dei menu (piena = collegata), se il Mac la mostra.
- Entrare da un altro dispositivo: "Chiedi al display", poi **Consenti** sul display se il numero è lo stesso. Dal Mac, più semplice: icona di BeCockpit in alto > "Impostazioni (nel browser)…", senza PIN. In alternativa il PIN, che si vede sul display (☰ premuto > "Altri dispositivi"). Il browser resta autorizzato 90 giorni, anche dopo un riavvio.
- Scrivere dal display: toccando un campo compare la tastiera a schermo. ☰ > "Scrivi un testo" manda il testo al computer in uso, dove si trova il cursore. I caratteri che la tastiera scelta non ha (per esempio le emoji) vengono rifiutati prima di scrivere.
- Più computer: nelle impostazioni, "Computer da comandare" (massimo 8). Mac con l'app e lo stesso token, chiavetta S3 (Wi-Fi, attaccata al computer, una ciascuno) o tastiera Bluetooth C3 (su una USB del Raspberry, un computer solo). Accanto a ☰ si sceglie quale comandare. Elenco in `server/computers.py`.
- Posizione della dock (in basso o in alto): nelle impostazioni.
- Aggiornamenti: `server/updates.py` (release di GitHub, SHA-256, prova, ritorno automatico), `server/container.py` per Docker. Numero di versione in `server/version.txt` e `app/build.sh`, uguali; `app/distribuisci.sh` crea anche `BeCockpit-X.Y-Raspberry.zip`, da allegare alla release: senza, compare solo l'avviso. Se servono pacchetti nuovi o modifiche a `install.sh`, scriverlo nelle note della release
- Blender: pagine Modella (pad con i gesti), Scolpisci (pennelli, dimensione e forza), Vista (con "Lancia render") e Anima. Sul pad: un dito sposta, ruota o scala; due dita girano la vista, pizzico per lo zoom, doppio tocco per inquadrare. Serve il componente `blender/becockpit`: `app/build.sh` crea `app/build/becockpit-blender.zip`, da trascinare nella finestra di Blender (4.2 o successivo). Parla solo con l'app per Mac, su un socket locale, ed esegue solo un elenco fisso di comandi.
- Il programma collegato si sceglie nel configuratore. Il Mac risponde solo sui programmi dei profili, mai sugli altri.
- **Mac**: in Impostazioni > Tastiera usare la sorgente "Italiano - PRO". Se `<` e `\` risultano scambiati,
  reimpostare il tipo di tastiera (ANSI/ISO). La mappa dei simboli su Mac è da verificare.
- **OBS**: Strumenti > Impostazioni server WebSocket, attivarlo; inserire IP del PC, porta e password.
- **Wirecast**: assegnare in Wirecast le scorciatoie alle inquadrature e creare tasti "Scorciatoia" uguali.

## Sicurezza
Usare solo sulla rete di casa o dello studio: il traffico non è cifrato (PIN compreso). I comandi verso
la S3 sono firmati, quindi senza token non si possono inviare tasti. Non esporre la porta 8080 su Internet.

## Stato
Server provato con test automatici. Firmware S3 provato su una scheda da 16 MB via Wi-Fi il 31/12/2026 (core esp32 2.0.9, non 3.x).
Server sul Pi 5 e app per Mac provati insieme via rete il 31/12/2026. GPIO, OBS e tasti multimediali non ancora provati.

## Profili pronti e icone
Base, Photoshop, Illustrator, InDesign, Final Cut Pro, DaVinci Resolve, Logic Pro, Blender, Bambu Studio, OBS, Wirecast.
Premiere, After Effects e Lightroom sono solo nella libreria del configuratore (non risultavano installati).
Le scorciatoie sono quelle predefinite delle app per come le conosco: **vanno provate sul Mac**.
- **Wirecast:** le combinazioni Ctrl+Alt+Shift+… sono libere e vanno assegnate alle voci corrispondenti nelle scorciatoie di Wirecast.
- **OBS:** serve il WebSocket attivo; il tasto microfono usa l'ingresso "Mic/Aux" (cambiarlo se ha un altro nome).
- **Icone:** disegnate per questo progetto, in `server/web/icons.js` (nessun logo delle app).

## Versionamento (GitLab e GitHub)
`.gitignore` esclude `secrets.h` e `software/data/` (password, PIN, token). Per scaricare il progetto:

    git clone <indirizzo del repository>

Non versionare mai `secrets.h` e `software/data/`: contengono password e token. Licenze: `../LICENZE.md`.
