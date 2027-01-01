# BeCockpit

**La pulsantiera per il Mac che sa che cosa stai facendo.**

![BeCockpit, rendering del case con lo schermo e i tasti](docs/img/vista-principale.png)

*Rendering del modello CAD, non una fotografia: il case è stato stampato una volta dall'autore ma non è collaudato. Altre immagini e simulazioni nella [galleria](docs/GALLERIA.md).*

Un Raspberry Pi 5 con uno schermo touch, accanto alla tastiera. Mostra i comandi del programma che usi: tasti, ma anche
slider, rotelle e gesti. Lo costruisci tu, resta in casa tua e il codice è aperto.

> **Progetto in sviluppo.** Il software funziona sul Mac dell'autore, ma molte funzioni non sono ancora state provate dal vero.
> Il case è stato stampato una volta dall'autore, ma **non è collaudato**: alcune misure e le temperature non sono verificate.

## Che cosa fa
- **Conosce il programma che hai davanti.** Ti propone "Passa a Logic", ma decidi tu: non cambia mai profilo da solo.
- **Non solo tasti.** Gesti sul pad per Blender, mixer e rotelle per Logic Pro, scene e audio per OBS.
- **Una touch bar come quella dei MacBook**, con volume, luminosità, F1–F12 e i tuoi tasti rapidi.
- **Macro e icone tue.** Più azioni con un tocco, e le tue immagini PNG sui tasti. Ogni tessera ricorda la sua scorciatoia.
- **Evita i tasti nel posto sbagliato.** Se il programma del profilo non è in primo piano, chiede prima di inviare.
- **Profili già pronti** per grafica, video, musica, 3D, browser, riunioni e dirette. Ne crea uno di base per i programmi che non conosce.
- **Si prepara anche da spenta.** I profili si modificano nell'app per Mac e si inviano quando vuoi.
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

## A che punto è
| Parte | Stato |
|---|---|
| Pulsantiera, app per Mac e collegamento via rete | in uso |
| Blender (pagina Modella) e rotelle di Logic Pro | confermati nell'uso |
| Configuratore nell'app per Mac | provato con un server di prova |
| OBS e Wirecast | collegati; comandi da provare dal vero |
| Scorciatoie dei profili pronti | in gran parte da provare |
| Macro, touch bar, icone personali | provate in simulazione |
| Tasti fisici e manopola | da collegare |
| Case stampabile | stampato una volta, non collaudato |

## Com'è fatta
Schermo touch, sei tasti, una manopola e il pulsante di accensione, con il Raspberry all'interno. *Rendering: il case
non è collaudato.*

![Esploso del case, rendering](docs/img/esploso.png)

## Che cosa serve
- Raspberry Pi 5 con Raspberry Pi OS e uno schermo touch
- un Mac sulla stessa rete

## Installazione
1. Copia la cartella `software/` sul Raspberry ed esegui `cd software && ./install.sh`. Alla fine mostra un PIN e un token.
2. Sul Mac [scarica l'app](https://github.com/iz0bec/becockpit/releases/latest) e mettila in Applicazioni. Non è autenticata da Apple: la prima volta si apre da Impostazioni di Sistema > Privacy e sicurezza > **Apri comunque** ([perché](docs/MANUALE-INSTALLAZIONE.md#4-app-per-mac)). In alternativa compilala con `software/app/build.sh`.
3. Concedi all'app il permesso Accessibilità e inserisci il token.
4. Nelle impostazioni della pulsantiera scrivi l'indirizzo mostrato dall'app.

**Manuali:** [installazione](docs/MANUALE-INSTALLAZIONE.md), con il confronto tra browser, app per Mac ed ESP32, e [uso](docs/MANUALE-USO.md). **[Materiali con foto e schema dei collegamenti (PDF)](docs/MATERIALI.pdf)**. Note tecniche in [software/README.md](software/README.md). PIN e token sono come password: non pubblicarli.

In più, un piccolo ricevitore ESP32 può comandare un secondo computer senza installarci nulla. Con Windows non è ancora stato provato.

## Le cartelle
| Cartella | Contenuto |
|---|---|
| `software/` | server del Raspberry, app per Mac, componente per Blender, firmware |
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

I nomi dei programmi citati appartengono ai rispettivi proprietari e indicano solo la compatibilità. BeCockpit non è
collegato a loro né approvato da loro.
