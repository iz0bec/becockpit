# BeCockpit

## Ridai la Touch Bar al tuo Mac e non solo...

![La touch bar di BeCockpit: tasti rapidi, volume, F1-F12 e comandi del Mac](docs/img/touchbar.png)

Apple l'ha tolta dai MacBook. BeCockpit te la riporta accanto alla tastiera, **sull'iPad che hai già** o su un dispositivo costruito da te:

- **esc e F1–F12** sempre a portata di dito
- **volume e luminosità** con il cursore: tocca e trascina
- **i tuoi tasti rapidi**, diversi per ogni programma, già pronti e che scorrono con il dito
- **le pagine del programma** con una pressione lunga
- **musica, Mission Control e muto** con un tocco

E sopra la barra c'è quello che la Touch Bar non aveva: una pulsantiera intera, che sa quale programma stai usando.

![BeCockpit su un iPad, con la touch bar in basso](docs/img/ipad-schermo.png)

*Schermate vere dell'interfaccia, riprese con un Mac simulato e le misure di un iPad.*

## Software o dispositivo: il risultato non cambia
BeCockpit è un **software**. Scegli tu dove farlo vivere:

| | **Solo software** | **Dispositivo dedicato** |
|---|---|---|
| Lo schermo | il tuo iPad, tablet o telefono | display touch da 7 pollici |
| Dove gira il server | sul Mac, in un container Docker | su un Raspberry Pi 5 |
| Che cosa compri | niente, se hai già un tablet | Raspberry, display e materiali per il case |
| Che cosa costruisci | niente | il case, da stampare e montare |
| Tasti fisici e manopola | no | **sì** (previsti, non ancora provati dal vero) |
| Si accende da sola | Docker deve essere avviato e il tablet sbloccato | **sì**, parte a tutto schermo |
| Con il Mac spento | non funziona | resta accesa, e può comandare altri computer |
| Collegamento | rete di casa | rete di casa, Bluetooth di riserva (sperimentale) |
| Altri computer, senza app | chiavetta ESP32-S3 | ESP32-S3 oppure ESP32-C3 |
| Autorizzare un altro dispositivo | con il PIN | sul display, oppure con il PIN |
| Batteria | quella del tablet | con la scheda X1201 (non ancora provata) |

**Uguali in tutti e due i casi:** touch bar, profili, macro, icone, programma attivo, volume, Blender, Logic Pro, OBS, Wirecast, copie di sicurezza e app per Mac. Il programma è lo stesso, e i profili passano da uno all'altro con un file.

**Da dove cominciare?** Dal software: lo provi subito, senza comprare nulla. Se ti piace, costruisci il dispositivo e ci porti i tuoi profili.

## La pulsantiera per il Mac che sa che cosa stai facendo

![BeCockpit, rendering del case con lo schermo e i tasti](docs/img/vista-principale.png)

*Rendering del modello CAD, non una fotografia: il case è stato stampato e collaudato dall'autore. Altre immagini e simulazioni nella [galleria](docs/GALLERIA.md).*

Mostra i comandi del programma che usi: tasti, ma anche slider, rotelle e gesti. Resta in casa tua e il codice è aperto.

> **Progetto in sviluppo.** Il software funziona sul Mac dell'autore, ma molte funzioni non sono ancora state provate dal vero.
> Il case è stato stampato e collaudato dall'autore. Restano da montare e provare tasti, manopola e scheda batterie X1201.

## Che cosa fa
- **I profili li fai tu.** Da zero, da un modello o copiandone uno: nome, tasti, icone, pagine. Quelli pronti sono solo un punto di partenza. [Come si fa](docs/MANUALE-USO.md#3-creare-e-modificare-i-profili).
- **Una finestra sul Mac che non ruba il posto.** Cliccala sul secondo monitor: il programma che usi resta davanti e riceve i tasti.
- **Più computer, una pulsantiera.** Fino a 8, ognuno con il suo nome: si cambia con un tocco. Sui Mac con l'app, sui PC con una chiavetta ESP32.
- **Conosce il programma che hai davanti.** Ti propone "Passa a Logic", ma decidi tu: non cambia mai profilo da solo.
- **Non solo tasti.** Gesti sul pad per Blender, mixer e rotelle per Logic Pro, scene e audio per OBS.
- **Macro e icone tue.** Più azioni con un tocco, e le tue immagini PNG sui tasti. Ogni tessera ricorda la sua scorciatoia.
- **193 icone originali in 9 set**, più i loghi di 16 programmi, per profili, pagine e tasti.
- **Evita i tasti nel posto sbagliato.** Se il programma del profilo non è in primo piano, chiede prima di inviare, oppure ci passa da sola, se lo scegli tu.
- **Profili già pronti** per ufficio (Word, Excel, PowerPoint, Pages, Numbers, Keynote), CAD, grafica, video, musica, 3D, browser, riunioni e dirette. Per un programma nuovo scegli il tipo e ne crea uno, con le scorciatoie comuni già dentro.
- **Passa anche al programma.** Tieni premuto un profilo e il suo programma viene davanti sul Mac, o si apre se è chiuso.
- **Si prepara anche da spenta.** I profili si modificano nell'app per Mac e si inviano quando vuoi.
- **Si aggiorna con un tocco**, sul Raspberry e in Docker. Se la versione nuova non parte, torna da sola quella di prima.
- **I profili sono al sicuro.** Copie automatiche, ripristino e file da condividere, senza password.
- **Dati in casa.** Nessun account e nessun cloud. I comandi al Mac viaggiano firmati.

## Come si presenta
Cambi programma e la pulsantiera ti propone i suoi comandi. *Simulazione: schermate vere dell'interfaccia applicate al
modello 3D, con il collegamento al Mac simulato.*

![Simulazione del cambio di profilo](docs/img/simulazione-profili.gif)

| | |
|---|---|
| ![Schermata per Photoshop](docs/img/schermata-photoshop.png) | ![Schermata per Blender](docs/img/schermata-blender.png) |
| ![Schermata per Logic Pro](docs/img/schermata-logic.png) | ![Scelta del profilo](docs/img/schermata-scelta-profilo.png) |

## Per chi usa Blender
Un pad con i gesti per spostare, ruotare e scalare, i pennelli da scultura a un tocco e la timeline sotto le dita. Un add-on collega Blender alla pulsantiera, che mostra lo stato vero. Solo per Mac, per ora.

![Scolpire con BeCockpit: pennelli, dimensione e forza](docs/img/blender-scolpisci.png)

**[Leggi la guida per Blender](docs/BLENDER.md)**. Ti manca un comando? L'autore spera nelle richieste della comunità: [scrivila qui](https://github.com/iz0bec/becockpit/issues/new?template=blender.yml).

## Sul Raspberry, un vero dispositivo
Si accende con la sua schermata d'avvio e va dritto alla pulsantiera, senza mostrare il desktop. Si riavvia e si spegne dal display.

![La schermata d'avvio di BeCockpit](docs/img/avvio.png)

## A che punto è
| Parte | Stato |
|---|---|
| Pulsantiera, app per Mac e collegamento via rete | in uso, anche da iPad |
| Server in Docker sul Mac | provato con Colima; con Docker Desktop da provare |
| Blender (pagina Modella) e rotelle di Logic Pro | confermati nell'uso |
| Configuratore nell'app per Mac | provato con un server di prova |
| OBS e Wirecast | collegati; comandi da provare dal vero |
| Scorciatoie dei profili pronti | in gran parte da provare |
| Macro, touch bar, icone personali | provate in simulazione |
| Tasti fisici e manopola | da collegare |
| Case stampabile | stampato e collaudato dall'autore |
| Scheda batterie X1201 | da montare e provare |

## Il dispositivo dedicato
Schermo touch, sei tasti, una manopola e il pulsante di accensione, con il Raspberry all'interno. *Rendering del modello CAD.*

![Esploso del case, rendering](docs/img/esploso.png)

## Installazione
Serve sempre un Mac con macOS 13 o successivo.

**Solo software (iPad, tablet o telefono)**
1. Installa Docker sul Mac, scarica il progetto ed esegui `cd software && docker compose up -d`.
2. [Scarica l'app per Mac](https://github.com/iz0bec/becockpit/releases/latest), dalle il permesso Accessibilità e il token.
3. Sull'iPad apri `http://INDIRIZZO-DEL-MAC:8080` ed entra con il PIN.

**Dispositivo dedicato (Raspberry Pi 5 con schermo touch)**
1. Copia `software/` sul Raspberry ed esegui `cd software && ./install.sh`.
2. Installa l'app per Mac come sopra.
3. Nelle impostazioni della pulsantiera scrivi l'indirizzo mostrato dall'app.

L'app non è autenticata da Apple: la prima volta si apre da Impostazioni di Sistema > Privacy e sicurezza > **Apri comunque** ([perché](docs/MANUALE-INSTALLAZIONE.md#4-app-per-mac)). In alternativa si compila con `software/app/build.sh`. PIN e token sono come password: non pubblicarli.

**Manuali:** [installazione](docs/MANUALE-INSTALLAZIONE.md), con il confronto tra browser, app per Mac ed ESP32, e [uso](docs/MANUALE-USO.md). **[Manuale completo in PDF](docs/MANUALE-COMPLETO.pdf)**, con materiali, montaggio e [schema elettrico](docs/SCHEMA-ELETTRICO.md). **[Materiali con foto e schema dei collegamenti (PDF)](docs/MATERIALI.pdf)**. Note tecniche in [software/README.md](software/README.md).

**E su un PC?** BeCockpit nasce per il Mac. Con una scheda ESP32-S3 mini può comandare anche un PC, con meno funzioni e senza installarci nulla: [che cosa funziona e che cosa no](docs/USO-SU-PC.md). Con Windows non è ancora stato provato.

## Le cartelle
| Cartella | Contenuto |
|---|---|
| `software/` | server (Docker o Raspberry), app per Mac, componente per Blender, firmware |
| `cad/`, `export/` | bozza del case |
| `docs/` | architettura, materiali, stampa e montaggio |

## Autore
Bartolomeo SANTORO IZ0BEC

## Licenza
BeCockpit è open source, con reciprocità: **puoi usarlo, studiarlo, modificarlo e anche venderlo, ma chi distribuisce una
versione modificata deve offrirne i sorgenti con la stessa licenza e conservare i nomi degli autori.**

- Software: [GPL 3.0 o successiva](LICENSE)
- Case: [CERN-OHL-S 2.0](cad/LICENSE)
- Nome e icona BeCockpit: non inclusi nelle licenze

I dettagli sono in [LICENZE.md](LICENZE.md). Il progetto è fornito **senza garanzia**.

Mac, MacBook e Touch Bar sono nomi di Apple, che non ha alcun rapporto con questo progetto. I nomi dei programmi citati appartengono ai rispettivi proprietari e indicano solo la compatibilità. BeCockpit non è
collegato a loro né approvato da loro.
