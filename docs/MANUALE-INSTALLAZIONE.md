# BeCockpit: manuale di installazione

Per l'uso di ogni giorno c'è il [manuale d'uso](MANUALE-USO.md). Tutto insieme, da stampare: [manuale completo in PDF](MANUALE-COMPLETO.pdf).

> **Progetto in sviluppo, senza garanzia.** Le parti non ancora provate dal vero sono segnalate.

## 1. Scegli come usarla
BeCockpit è un software. Lo schermo può essere un iPad che hai già, oppure un dispositivo costruito da te: **il risultato non cambia**.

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

**Consiglio:** comincia dal software. Se ti piace, costruisci il dispositivo più avanti.

### Le parti
- **Server**: conserva i profili e prepara le schermate. Gira sul Mac (Docker) o sul Raspberry. Serve sempre.
- **Schermo**: iPad, tablet, telefono, browser o il display del dispositivo.
- **App per Mac**: riceve i comandi e preme i tasti. Serve in tutti e due i casi.
- **ESP32**: un piccolo ricevitore che si presenta come una tastiera. Serve solo per i computer su cui non vuoi installare nulla.

### Browser, app per Mac o ESP32?
| | Browser (web) | App per Mac | ESP32-S3 (chiavetta USB) | ESP32-C3 (Bluetooth) |
|---|---|---|---|---|
| A cosa serve | usare e configurare la pulsantiera | comandare il Mac | comandare un computer senza app | comandare un computer senza app |
| Dove si mette | telefono, tablet o computer | sul Mac | USB del computer da comandare | USB del Raspberry (solo dispositivo) |
| Come si collega | rete di casa | rete di casa | Wi-Fi a 2,4 GHz | Bluetooth LE |
| Da installare sul computer comandato | – | l'app | nulla | nulla, solo l'abbinamento |
| Scorciatoie, testo e macro | li invia al computer in uso | sì | sì | sì |
| Sa quale programma hai davanti | no | **sì** | no | no |
| Apre i programmi | no | **sì** | no | no |
| Volume | no | **cursore con il livello vero** | tasti più e meno | tasti più e meno |
| Logic, Blender, Wirecast con i valori veri | no | **sì** | no | no |
| Modifica dei profili | sì, a server acceso | **sì, anche a server spento** | no | no |
| Impostazioni | sì | no, si aprono nel browser | no | no |
| Stato | in uso | in uso | provato su un Mac; Windows mai provato | provato su un Mac; Windows mai provato |

**In breve:** per comandare un Mac bastano il server e l'app. Il browser è lo schermo, e serve anche per configurare. L'ESP32 serve solo per i PC, o per computer senza l'app.

OBS è un caso a parte: il server gli parla direttamente in rete, senza passare dall'app né dall'ESP32.

## 2. Che cosa serve
**In tutti e due i casi:** un Mac con macOS 13 o successivo.

**Solo software**
- un iPad, un tablet o un telefono sulla stessa rete del Mac
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) o [Colima](https://github.com/abiosoft/colima)

**Dispositivo dedicato**
- Raspberry Pi 5 con Raspberry Pi OS (versione con desktop) e uno schermo touch
- un alimentatore adatto: il Pi 5 chiede 5 V 5 A. Un cavo inadatto può causare cali di tensione e rovinare i file della microSD
- facoltativi: sei tasti, una manopola, un ESP32

## 3. Il server
Segui **una sola** delle due strade.

### Strada A: sul Mac, senza Raspberry
> Provata con Colima, con l'app per Mac in modalità di prova. Con Docker Desktop **non ancora provata**.

1. Avvia Docker, poi apri il Terminale e scarica il progetto:

       git clone https://github.com/iz0bec/becockpit.git
       cd becockpit/software

2. Avvia il server. La prima volta serve qualche minuto:

       docker compose up -d

3. Leggi il PIN e il token:

       docker compose exec becockpit grep -E 'pin|device_token' /data/config.json

4. Installa l'app per Mac (parte 4) e dalle il token. L'indirizzo dell'app è già impostato.
5. Trova l'indirizzo del Mac in Impostazioni di Sistema > Wi-Fi > Dettagli. Sull'iPad apri `http://INDIRIZZO:8080` ed entra con il PIN.

Per usarla a tutto schermo, in Safari: Condividi > **Aggiungi alla schermata Home**. Per non far spegnere lo schermo: Impostazioni dell'iPad > Schermo e luminosità > Blocco automatico.

Da sapere:
- Il Mac deve essere acceso e Docker avviato. Nelle impostazioni di Docker Desktop si può farlo partire all'accesso.
- L'indirizzo del Mac può cambiare. Per usare il nome, avvia il server così: `BECOCKPIT_NAMES=nome-del-mac.local docker compose up -d`.
- Se OBS è sullo stesso Mac, il suo indirizzo nelle impostazioni è `host.docker.internal`.
- Tasti fisici, Bluetooth ed ESP32-C3 non funzionano in Docker.
- I profili restano in un volume di Docker anche se aggiorni. `docker compose down -v` li **cancella**: prima scarica un file dal configuratore.

### Strada B: su un Raspberry
1. Installa Raspberry Pi OS con desktop e collegalo alla rete. Dagli il nome `becockpit`: lo troverai come `becockpit.local`.
2. Scarica il progetto sul Raspberry ed entra nella cartella `software`:

       git clone https://github.com/iz0bec/becockpit.git
       cd becockpit/software

3. Esegui l'installazione, **senza** `sudo`:

       ./install.sh

4. Alla fine compaiono un **PIN** e un **token**. Il token serve tra poco, sul Mac.
5. Riavvia: la pulsantiera si apre a tutto schermo.

**Schermata d'avvio BeCockpit (facoltativa).** All'accensione mostra il logo e poi direttamente la pulsantiera, senza il desktop del Raspberry:

       splash/installa.sh

Riscrive alcuni file d'avvio, dopo averne fatto una copia: non togliere la corrente mentre lavora. Poi riavvia. `splash/installa.sh --desktop` fa tornare il desktop, `splash/installa.sh --togli` rimette tutto come prima. Serve Raspberry Pi OS con desktop e accesso automatico.

PIN e token sono come password: non pubblicarli e non metterli in una foto.

## 4. App per Mac
### Scaricarla
1. Vai alla pagina [Releases](https://github.com/iz0bec/becockpit/releases/latest) e scarica `BeCockpit-…-Mac.zip`.
2. Apri lo zip e trascina **BeCockpit** nella cartella Applicazioni.
3. Aprila. La prima volta macOS la blocca: è previsto, vedi qui sotto.

### "Apple non può verificare l'app": il problema della firma
**Perché succede.** macOS apre senza avvisi solo le app firmate con un certificato "Developer ID" e controllate da Apple (autenticazione, o *notarizzazione*). Serve l'iscrizione a pagamento all'Apple Developer Program, che questo progetto oggi non ha. L'avviso non vuol dire che è stato trovato un virus: vuol dire che Apple non ha controllato l'app e non garantisce chi l'ha fatta.

**Come risolvere.**
1. Prova ad aprire l'app, poi chiudi l'avviso. **Non** scegliere "Sposta nel Cestino".
2. Apri **Impostazioni di Sistema > Privacy e sicurezza** e scendi fino alla parte Sicurezza.
3. Accanto al messaggio su BeCockpit premi **Apri comunque** e conferma con la password o Touch ID.
4. Da quel momento si apre normalmente. Dopo un aggiornamento può servire di nuovo.

Il pulsante compare solo dopo aver provato ad aprire l'app, e resta disponibile per circa un'ora. Su un Mac gestito da scuola o azienda può essere bloccato.

**Fallo solo per questa app, scaricata dalla pagina indicata sopra.** Non disattivare le protezioni del Mac per tutte le app: non serve.

**Controllare il file.** Nella pagina dell'app è scritto il codice SHA-256 dello zip. Nel Terminale il comando qui sotto deve dare lo stesso codice:

    shasum -a 256 ~/Downloads/BeCockpit-*-Mac.zip

**L'altra conseguenza: il permesso Accessibilità.** Senza un certificato, per macOS ogni versione è un'app diversa. Dopo un aggiornamento il permesso può risultare attivo ma non funzionare: la soluzione è nella parte [Aggiornare](#8-aggiornare).

**Evitare il problema.** Puoi compilare l'app da solo, come spiegato sotto: quella creata sul tuo Mac si apre senza questo avviso. Se hai un certificato di Xcode, anche gratuito, `SIGN_ID="nome del certificato" software/app/build.sh` conserva anche il permesso Accessibilità da una versione all'altra.

L'app contiene le versioni per chip Apple e per Intel. **Su Intel non è mai stata provata.**

### Oppure compilarla
Servono gli strumenti di Xcode (`xcode-select --install`). Poi:

    software/app/build.sh

L'app si trova in `software/app/build/BeCockpit.app`.

### Collegarla
1. Concedi il permesso **Accessibilità** quando viene chiesto: senza, l'app non può premere i tasti.
2. Premi **Imposta token…** e incolla il token del server.
3. Solo con il Raspberry: la finestra dell'app mostra un indirizzo. Sul display tieni premuto ☰ per un secondo, apri le impostazioni e scrivilo in **Computer da comandare**, alla voce **Indirizzo del Mac**.
4. Premi **Salva impostazioni** e poi **Prova collegamento**.
5. Sul Mac scegli la tastiera giusta: per quella italiana, la sorgente "Italiano - PRO".

| Permesso chiesto da macOS | Perché |
|---|---|
| Accessibilità | premere i tasti. Obbligatorio |
| Rete locale | parlare con il server |
| Bluetooth | collegamento di riserva (sperimentale). Si abbina con un pulsante: [manuale d'uso, capitolo 12](MANUALE-USO.md) |
| Automazione | solo per Wirecast |

**Hai più di un Mac?** Installa l'app su ognuno, con lo stesso token: il menu dell'app ha **Copia il token per un altro Mac**. Poi [aggiungili all'elenco](MANUALE-USO.md#12-più-computer).

L'app resta in ascolto anche a finestra chiusa. Con un clic sull'icona nel Dock si apre il Cockpit.

## 5. Blender, Logic Pro, OBS e Wirecast
- **Blender** (4.2 o successivo): scarica `becockpit-blender.zip` dalla stessa pagina dell'app e trascinalo nella finestra di Blender. Tutto il resto è nella [guida per Blender](BLENDER.md).
- **Logic Pro**: di solito riconosce BeCockpit da solo. Altrimenti: Superfici di controllo > Configurazione > Nuovo > Installa > Mackie Control, con le porte "BeCockpit".
- **OBS**: Strumenti > Impostazioni server WebSocket, attivalo. Poi scrivi indirizzo, porta e password nelle impostazioni della pulsantiera.
- **Wirecast**: alla prima apertura della pagina Regia, macOS chiede il permesso di controllarlo.

## 6. Un PC o altri computer, con ESP32 (facoltativo)
Su ogni Mac basta l'app. Per un computer senza app serve una scheda ESP32, che si presenta come una tastiera:

- **ESP32-S3 mini** (consigliata): si attacca alla USB del computer e riceve i comandi via Wi-Fi. Va bene anche senza Raspberry. Ne serve una per computer.
- **ESP32-C3 mini**: si attacca al Raspberry e fa da tastiera Bluetooth. Comanda un computer solo.

Su un PC **non funziona tutto**. Che cosa va, che cosa no e come si prepara la scheda: [BeCockpit su un PC, con ESP32](USO-SU-PC.md). Con Windows non è mai stato provato.

## 7. Tasti fisici e manopola (solo dispositivo, facoltativi)
> Il programma li prevede, ma **non sono ancora stati provati** con tasti veri.

Servono sei switch tipo MX e una manopola EC11 o un modulo KY-040. Non servono circuito stampato, resistenze o diodi.

**Raspberry spento e scollegato mentre colleghi i fili. Mai 5 V su questi piedini: si può danneggiare il Raspberry.**

![Schema dei collegamenti di tasti e manopola](img/schema-collegamenti.svg)

Lo schema è anche nel [PDF dei materiali](MATERIALI.pdf), con le foto dei pezzi. Per batterie, alimentazione e display c'è lo [schema elettrico completo](SCHEMA-ELETTRICO.md).

| Comando | GPIO | Piedino |
|---|---|---|
| Tasto 1 | 17 | 11 |
| Tasto 2 | 27 | 13 |
| Tasto 3 | 22 | 15 |
| Tasto 4 | 23 | 16 |
| Tasto 5 | 24 | 18 |
| Tasto 6 | 25 | 22 |
| Manopola, A (CLK) | 5 | 29 |
| Manopola, B (DT) | 13 | 33 |
| Manopola, pressione (SW) | 26 | 37 |
| Massa comune (GND) | – | 39 |

- Ogni tasto ha due contatti: uno va al suo GPIO, l'altro alla massa comune. Non c'è un verso.
- EC11: dal lato con tre contatti, quello centrale va a massa e gli altri due sono A e B. Dal lato con due, uno è la pressione e l'altro va a massa.
- KY-040: GND a massa e **+ a 3,3 V (piedino 1)**, mai a 5 V.
- Se la manopola gira al contrario, scambia A e B.

Prova un solo tasto prima di saldare gli altri. Le funzioni si scelgono nel configuratore.

## 8. Aggiornare
**Dalla versione 1.5 basta un tocco** sulla pulsantiera, con il Raspberry e con Docker: [come funziona](MANUALE-USO.md). Per passare **alla** 1.5 da una versione precedente, o se la pulsantiera scrive che una versione va installata a mano, usa i comandi qui sotto.

**Raspberry:** dalla cartella `becockpit`:

    git fetch
    git reset --hard origin/main
    cd software && ./install.sh

Profili, PIN e token restano. `git reset` cancella invece le modifiche che hai fatto tu ai file del programma: se ne hai, salvale prima. Un semplice `git pull` può fermarsi con un errore, se prima hai aggiornato con il pulsante.

**Novità che il pulsante non installa.** Il pulsante aggiorna la pulsantiera, non il resto del Raspberry. Per avere il comando `becockpit` e il pulsante **Aggiornamento del sistema**, arrivati con la 1.6, esegui **una volta** i comandi qui sopra. Per togliere l'aggiornamento del sistema: `./sistema/installa.sh --togli`, dalla cartella `software`.

**Docker:** dalla cartella `becockpit`, `git pull` e poi `cd software && docker compose up -d --build`. Profili, PIN e token restano.

**App per Mac:** scarica la versione nuova e sostituisci quella vecchia. Con l'app scaricata, macOS può chiedere di nuovo il permesso Accessibilità: se i tasti non partono, in Privacy e sicurezza > Accessibilità togli BeCockpit dall'elenco e aggiungilo di nuovo.

## 9. Sicurezza
- Usala solo sulla rete di casa o dello studio, e non aprire le sue porte verso Internet. Senza HTTPS il traffico non è cifrato.
- I comandi al computer sono firmati: senza token nessuno può inviare tasti.
- Non condividere `secrets.h` e la cartella `software/data/`.
- Il case è stato stampato e collaudato dall'autore. La parte con la X1201 e le batterie **non è ancora stata montata**: falla controllare a una persona qualificata.

### HTTPS, per chi ha una CA in casa (facoltativo)
Senza HTTPS, da iPad e browser il PIN e i testi viaggiano **in chiaro** nella rete di casa: non usare "Scrivi un testo" per le password. Con HTTPS quel tratto è cifrato e si apre senza scrivere la porta. Il tratto tra la pulsantiera e il Mac è a parte: i comandi sono firmati, quindi non si possono falsificare, ma via rete si possono leggere. Via Bluetooth sono cifrati.

Servono:
- una **CA con ACME**, per esempio step-ca, e il file del suo certificato principale (`root.crt`);
- un **nome nel DNS di casa** che porti alla pulsantiera, per esempio `becockpit.casa.lan`. Anche la CA deve poterlo trovare;
- le porte **80 e 443** libere;
- il certificato principale installato su ogni iPad o computer che apre la pagina. Sull'iPad va anche attivato in Impostazioni > Generali > Info > Attendibilità certificati.

**Sul Raspberry**, nella cartella `software`:

    ./https/installa.sh becockpit.casa.lan https://ca.casa.lan/acme/acme/directory root.crt

Per tornare indietro: `./https/installa.sh --togli`.

**In Docker**, nella cartella `software`:
1. Copia il certificato principale in `https/root.crt`.
2. Crea il file `.env`:

       COMPOSE_FILE=compose.yaml:https/compose.yaml
       BECOCKPIT_HTTPS=becockpit.casa.lan
       BECOCKPIT_CA=https://ca.casa.lan/acme/acme/directory

3. Avvia con `docker compose up -d`.

Poi apri `https://becockpit.casa.lan` e scrivi di nuovo il PIN. Il certificato si rinnova da solo. La porta 8080 resta aperta, in chiaro, perché la usa l'app per Mac.

> Non mettere un altro proxy davanti alla pulsantiera se non aggiunge l'intestazione `X-Forwarded-For`: chi passa di lì sembrerebbe il display ed entrerebbe **senza PIN**. Caddy, usato qui, la aggiunge sempre. Non esporre la pulsantiera su Internet.

## 10. Se qualcosa non va
| Problema | Che cosa controllare |
|---|---|
| "Mac non raggiungibile" | l'app è aperta? L'indirizzo è quello mostrato dall'app? Stessa rete? |
| "…rifiuta i comandi: controlla il token" | incolla di nuovo nell'app il token del server |
| Collegato, ma i tasti non fanno nulla | permesso Accessibilità; nessun menu aperto sul Mac |
| Escono simboli sbagliati | tastiera scelta nelle impostazioni e sul Mac |
| L'iPad non apre la pagina | stessa rete? Docker avviato? L'indirizzo del Mac è cambiato? Il firewall del Mac blocca Docker? |
| Lo schermo resta vuoto | Raspberry: `systemctl status becockpit`. Docker: `docker compose logs` |
| Il Raspberry si blocca o i file si rovinano | `vcgencmd get_throttled`: un valore diverso da `0x0` indica di solito un problema di alimentazione o temperatura |
| OBS non risponde | server WebSocket attivo, indirizzo, porta e password |
