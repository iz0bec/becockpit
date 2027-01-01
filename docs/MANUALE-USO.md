# BeCockpit: manuale d'uso

Per installarla c'è il [manuale di installazione](MANUALE-INSTALLAZIONE.md), con il confronto tra browser, app per Mac ed ESP32. Tutto insieme, da stampare: [manuale completo in PDF](MANUALE-COMPLETO.pdf).

**Vale allo stesso modo su iPad, tablet, telefono e sul dispositivo con il Raspberry.** Dove qualcosa cambia, è scritto. "Display" indica lo schermo del dispositivo.

Le immagini sono schermate vere dell'interfaccia, riprese con un Mac simulato.

## 1. Le basi
![La pulsantiera con la touch bar](img/touchbar-schermo.png)

- Le **tessere** sono i comandi del programma. Sotto il nome c'è la scorciatoia da tastiera, come promemoria.
- **☰ con un tocco**: elenco dei profili.
- **☰ premuto per un secondo**: configuratore e impostazioni. Si aprono anche da ☰ > **Crea o modifica**.
- **"Passa a …"**: appare quando sul Mac apri un programma che ha un profilo. Il profilo non cambia mai da solo.
- **☰ arancione**: il programma di questo profilo non è davanti. Se tocchi un tasto, prima ti chiede che cosa fare ([capitolo 8](#8-usarla-da-telefono-tablet-o-computer)).
- **"＋ Profilo per …"**: crea un profilo di base per un programma che non ne ha uno.

## 2. Touch bar
Nera, con le sole icone, come quella dei MacBook.

![La touch bar: tasti rapidi, volume, F1-F12 e comandi del Mac](img/touchbar.png)

Da sinistra:

| Parte | Che cosa fa |
|---|---|
| **esc** | il tasto esc |
| **☰** | profili |
| Pagine | le pagine del programma; quella aperta è più chiara |
| Tasti rapidi | i comandi che scegli tu. Se sono troppi, scorri con il dito |
| **fn** | i tasti da F1 a F12 |
| **‹** | tutti i comandi del Mac: luminosità, Mission Control, musica, volume |
| Sole e altoparlante | i cursori di luminosità e volume |
| Altoparlante barrato | muto |

**Cursori.** Tocca l'altoparlante e trascina, anche senza staccare il dito. ✕ chiude. Il volume mostra il livello vero del Mac. La luminosità va a scatti, e funziona solo sugli schermi che il Mac sa regolare.

**Touch bar o dock.** Per passare alla dock, con le sole pagine: **‹** e poi **Dock**. Per tornare indietro, il pulsante a destra della dock. Nelle impostazioni si sceglie anche se tenere la barra in basso o in alto.

**Tasti rapidi.** I profili pronti li hanno già, da 6 a 12 comandi tra i più usati. Non ci sono in OBS e Wirecast, per non andare in onda per sbaglio mentre scorri: lì la barra mostra i tasti fisici da 1 a 5.

**Scorrere.** Se i tasti non ci stanno tutti, il bordo della parte centrale sfuma. Trascina il dito sulle icone, a sinistra o a destra. I lati restano fermi. Un tocco breve preme il tasto.

**Cambiare pagina.** Tocca la pagina che vuoi, oppure tieni premuto mezzo secondo, senza muovere il dito, su un punto qualsiasi della parte centrale. Se le pagine sono due passi all'altra; se sono di più si apre la scelta. Il tasto sotto il dito non parte.

**Nome delle pagine.** Nella scelta tocca **Rinomina questa**, oppure apri il configuratore: il nome è accanto all'elenco delle pagine. Poi **Salva**. Senza un nome si chiamano "Pagina 1", "Pagina 2" e così via.

**Cambiarli.** Nel configuratore sono i posti da "Barra 1" a "Barra 16", diversi per ogni profilo.

## 3. Creare e modificare i profili
**I profili sono tuoi.** Quelli pronti sono solo un punto di partenza: puoi cambiarli, copiarli, cancellarli o farne uno da zero, anche con due soli tasti. Un profilo può servire a un programma, ma anche a un lavoro: "Fatture", "Podcast", "Casa".

**Si apre così:** tocca **☰** e poi **Crea o modifica**. Va bene anche tenere premuto ☰ per un secondo, o **Profili…** nell'app per Mac. Da iPad, browser o app si scrive più comodamente che dal display.

![La pagina per creare e modificare i profili](img/manuale-profili.png)

| | |
|---|---|
| **1** | il profilo che stai modificando |
| **2** | **Nuovo profilo**: da zero, da un modello o da uno pronto |
| **3** | **Duplica**: una copia da cambiare, l'originale resta com'è |
| **4** | il nome, come appare in ☰ |
| **5** | il programma collegato, se c'è |
| **6** | il nome della pagina; a destra **➕ Pagina** ne aggiunge una |
| **7** | i posti: toccane uno per riempirlo |
| **8** | che cosa fa il tasto scelto |
| **9** | **Salva**: prima di premerlo non cambia niente |

### Un profilo da zero, passo per passo
1. **➕ Nuovo profilo > Vuoto, da zero.**
2. Scrivi il nome.
3. Se serve a un programma, sceglilo in **Programma collegato**. Così la pulsantiera ti propone "Passa a …" quando lo apri, e non manda i tasti al programma sbagliato. Se vale ovunque, lascia **Nessun programma**.
4. Tocca il posto **1**.
5. Scegli un comando in **Dalla libreria**: nome, icona e scorciatoia si compilano da soli. Oppure scrivi tu l'**Etichetta** e la scorciatoia.
6. Ripeti con gli altri posti. Quelli vuoti restano vuoti.
7. **💾 Salva**, poi provalo su un documento di prova.

**Se il programma non è nell'elenco**, aprilo sul Mac e tocca **＋ Profilo per …** nella barra: il profilo nasce già collegato. Poi lo cambi come vuoi. Nella finestra Cockpit dell'app lo trovi anche in Programma collegato, con scritto "davanti adesso".

### Partire da uno che c'è già
- **Cambiarlo:** sceglilo in alto e modifica. Anche quelli pronti.
- **Copiarlo:** **⧉ Duplica**, poi cambia nome e tasti. Comodo per avere "Word" e "Word tesi".
- **Da un modello:** in **➕ Nuovo profilo** ci sono i tipi di programma, per esempio Presentazioni o CAD 3D, con i comandi comuni già messi.

### Che cosa può fare un tasto
| Tipo di azione | Che cosa fa |
|---|---|
| Scorciatoia | preme una combinazione, per esempio `cmd+shift+t`. Con una tastiera vera tocca **Registra** e premila |
| Scrivi testo | scrive un testo dove si trova il cursore |
| Multimedia | volume, musica, luminosità |
| OBS, Wirecast | scene, inquadrature, registrazione, diretta |
| Cambia profilo | apre un altro profilo |
| **Macro** | più azioni, una dopo l'altra. Può anche aprire un programma |

Di ogni tasto scegli anche icona e colore. **Svuota tasto** libera il posto.

### Pagine, tasti fisici e touch bar
- Ogni profilo ha fino a **6 pagine** da 15 tasti, con nome e icona.
- Sotto le tessere ci sono i **tasti fisici** con la manopola e i **tasti rapidi** della touch bar. Nelle pagine dopo la prima, un posto vuoto si comporta come nella prima.

### Cancellare, tornare indietro, condividere
- **🗑 Elimina** toglie il profilo, **🗑 Pagina** la pagina. Un profilo pronto cancellato non torna con gli aggiornamenti.
- Hai sbagliato e non hai salvato? **✕ Chiudi**, e non cambia niente.
- Hai già salvato? In fondo, **Copie di sicurezza > Ripristina**: c'è una copia di prima di ogni modifica.
- **Scarica questo profilo** crea un file da dare ad altri o da portare su un'altra pulsantiera, dove si apre con **Carica un file**.

Si possono avere fino a 100 profili.

## 4. Macro
Una macro esegue fino a 30 passi con un solo tocco: scorciatoie, testi, apertura di programmi, comandi multimediali e OBS, pause.

![I passi di una macro](img/manuale-macro.png)

1. Come azione scegli **Macro**.
2. Aggiungi i passi con **＋ Passo** e **＋ Pausa**. Le frecce li spostano, ✕ li toglie.
3. Per più scorciatoie di fila usa **Registra**.
4. Salva e prova su un documento di prova.

Da sapere:
- **Per fermarla tocca un tasto qualsiasi.**
- Si ferma da sola se sul Mac cambi programma, per non scrivere nel posto sbagliato.
- Dopo "Apri programma" aspetta che il programma sia davanti, al massimo 10 secondi.
- Se un programma è lento, aggiungi una pausa.
- Le pause durano al massimo 10 secondi l'una e un minuto in tutto.
- Una macro non può avviare la diretta, cambiare profilo o chiamare un'altra macro.
- **Non scrivere password** nei testi: i profili finiscono nei file e nelle copie.

## 5. Le icone
Nel configuratore puoi cambiare tre icone: **Icona del profilo**, **Icona della pagina** e **Icona del tasto**. Toccane una per aprire la scelta.

Ci sono 193 disegni in 9 set: Comandi, Ufficio, Disegno e foto, 3D e CAD, Video, Musica, Riunioni, Web e computer, Simboli. Il set **Programmi** ha i loghi di 16 programmi, per esempio Blender, OBS, VLC e Spotify. L'ultimo, **Le tue icone**, raccoglie le tue immagini.

I profili pronti hanno già la loro icona: il logo, quando la sua raccolta lo permette, altrimenti un disegno di BeCockpit. Per i programmi senza logo, come Word o Photoshop, puoi caricare tu l'icona come PNG.

### Le tue icone
![Due tessere con icone personali](img/manuale-icone.png)

1. Nel configuratore scegli un tasto e apri **Icona del tasto**.
2. Tocca il set **Le tue icone** e premi **Carica PNG**. Puoi sceglierne più di una.
3. Le icone restano nel tuo set, pronte per tutti i tasti.

- Meglio quadrate e con lo sfondo trasparente. Vengono ridotte a 144 x 144 punti.
- Si caricano dall'app per Mac o da un browser; dal display si possono solo scegliere.
- Senza nome sul tasto, l'icona diventa più grande.
- Il set contiene fino a 200 icone. Per toglierne una, prima cambia i tasti che la usano.
- Se esporti un profilo, le sue icone viaggiano nel file. Condividi solo icone che hai il diritto di usare.

## 6. Preparare i profili a pulsantiera spenta
Nell'app per Mac apri **Profili…**. Le schermate sono le stesse.

1. Modifica e salva: le modifiche restano sul Mac.
2. Con la pulsantiera accesa premi **Invia alla pulsantiera**.
3. Se i profili sono cambiati da entrambe le parti, scegli quali tenere.

La prima volta serve la pulsantiera accesa.

## 7. Copie di sicurezza
- Prima di ogni modifica si crea una copia dei profili. Restano le ultime 30.
- Nel configuratore puoi **ripristinare** una copia, **scaricare** tutti i profili o uno solo, e **caricare** un file.
- Il file non contiene PIN, token e password delle impostazioni, ma contiene i testi scritti nei tasti.
- Le copie automatiche non contengono le immagini delle icone. Per conservare anche quelle, scarica un file.

## 8. Usarla da telefono, tablet o computer
![BeCockpit su un iPad](img/ipad-schermo.png)

Con il Raspberry apri nel browser `http://becockpit.local:8080`. Con il server sul Mac apri `http://INDIRIZZO-DEL-MAC:8080`. Poi entra in uno di questi modi:

- **Chiedi al display** (solo Raspberry): sui due schermi compare lo stesso numero, poi premi **Consenti** sul display.
- **Dal Mac**: nell'app scegli **Impostazioni (nel browser)…**, senza PIN.
- **Con il PIN**: con il Raspberry si legge sul display, tenendo premuto ☰, in "Altri dispositivi". Con Docker si legge dal Terminale, come nel manuale di installazione.

Il browser resta autorizzato per 90 giorni.

### Sullo stesso Mac che comandi
Con due monitor puoi tenere il Cockpit su uno e lavorare sull'altro. Il modo migliore è la **finestra Cockpit dell'app per Mac**: clicca l'icona di BeCockpit nel Dock, o **Apri il Cockpit** nel suo menu.

- **Si clicca senza che passi davanti**: il tuo programma resta attivo e riceve i tasti.
- È una finestra normale: può stare dietro alle altre, e ricorda misura e monitor. Si entra senza PIN.
- **Si ridimensiona** trascinando un bordo o un angolo: i tasti grandi crescono, l'elenco dei profili ne mostra di più e la barra si mette su due righe, così i tasti rapidi si vedono senza scorrere.
- **Pulsante giallo**: la riduce nel Dock. **Pulsante rosso**: la chiude, e l'app resta in ascolto. Per riaverla, clicca l'icona di BeCockpit nel Dock.
- **Puntina** in alto a destra: la tiene sempre davanti a tutto. Un altro clic la libera.
- Prende la tastiera solo mentre scrivi in un suo campo.
- **Con più di un Cockpit** (per esempio il Raspberry e uno con Docker), accanto alla puntina c'è il nome di quello mostrato: cliccalo e scegli l'altro. La stessa scelta è nel Dock, con il tasto destro sull'icona di BeCockpit, in **Cockpit da mostrare**.
  - **Automatico: quello acceso** è la scelta di partenza: se quello mostrato si spegne, dopo circa 10 secondi la finestra passa all'altro. Non torna indietro da sola quando il primo si riaccende.
  - Se invece ne scegli uno per nome, la finestra resta su quello e lo aspetta anche da spento.
  - Ogni Cockpit deve conoscere l'indirizzo del Mac e avere lo stesso token. Profili e impostazioni sono separati.

Anche il **browser** va bene, ma quando ci clicchi passa davanti lui. Perciò, se premi un tasto per un programma che è aperto ma non è davanti, la pulsantiera chiede:

| Risposta | Che cosa succede |
|---|---|
| **Sì** | passa al programma; poi premi il tasto |
| **Sempre** | passa al programma e manda il tasto. Da quel momento lo fa senza chiedere |
| **No** | non succede niente |

Si cambia nelle impostazioni, alla voce **Se il programma del profilo è aperto ma non è davanti**. Il tasto parte solo dopo aver controllato che il programma sia arrivato davanti. Se il programma è chiuso, chiede sempre.

OBS e Wirecast non ne hanno bisogno: i loro comandi arrivano anche con il browser davanti.

## 9. Scrivere dallo schermo
☰ > **Scrivi un testo**: il testo arriva al computer in uso, dove si trova il cursore. Al massimo 300 caratteri.

## 10. Programmi con comandi speciali
| Programma | Che cosa trovi | Stato |
|---|---|---|
| [Blender](BLENDER.md) | pad con i gesti: un dito sposta, ruota o scala; due dita girano la vista | pagina Modella confermata nell'uso |
| Logic Pro | mixer, rotelle e trasporto con i valori veri | rotelle confermate nell'uso |
| OBS | scene, mixer, registrazione, diretta con conferma | comandi da provare dal vero |
| Wirecast | inquadrature con il loro nome, messa in onda, registrazione. I comandi arrivano anche se davanti c'è un altro programma | comandi da provare dal vero |

Per Blender c'è una guida a parte, con l'add-on, i gesti e come chiedere nuove funzioni: [BeCockpit per Blender](BLENDER.md).

Le scorciatoie degli altri profili pronti sono **in gran parte da provare**: se una non corrisponde, cambiala nel configuratore.

## 11. Profili pronti e profili nuovi
### Già pronti
| Tipo | Programmi |
|---|---|
| Per tutti | Base |
| Ufficio | Word, Excel, PowerPoint, Pages, Numbers, Keynote |
| CAD e 3D | Blender, Bambu Studio, SolidCraft, Mitcad, CADCraft |
| Grafica e foto | Photoshop, Illustrator, InDesign, VectorCraft, PhotoCraft, Foto |
| Video | Final Cut Pro, DaVinci Resolve |
| Musica e riproduzione | Logic Pro, Musica, Spotify, VLC, IINA, Kodi |
| Dirette e riunioni | OBS, Wirecast, StreamYard, Zoom, Google Meet |
| Browser | Firefox, Safari, Chrome, Opera |
| Sistema | Finder, iTerm |

### Nella libreria, da aggiungere con un tocco
Questi non compaiono da soli, per non riempirti l'elenco. Quando apri il programma sul Mac tocca **＋ Profilo per …**: arriva quello già fatto. Oppure, nel configuratore, **➕ Nuovo profilo > Pronto: …**

| Tipo | Programmi |
|---|---|
| Suite ArtCraft | DeckCraft, WordCraft, GridCraft, DesignCraft, FigCraft, FilmCraft, EffectCraft, LightCraft, AniCraft, SoundCraft, PdfCraft, TextureCraft, MaterialCraft, StencilCraft |
| Altri programmi "Craft" | MailCraft, ShapeCraft, PCBCraft, ConstructCraft |
| Utilità del Mac | Vorssaint, Raycast |
| Adobe | Premiere Pro, After Effects, Lightroom |

Le scorciatoie dei programmi "Craft" e di Vorssaint sono state lette nei programmi stessi o nei loro sorgenti, versioni di gennaio 2027. Non sono ancora state provate una per una.

**Vorssaint:** molte sue scorciatoie sono spente finché non le accendi nelle impostazioni di Vorssaint. Se un tasto non fa niente, guarda prima lì. Se ne hai cambiata una, cambiala anche nel tasto.

**Raycast:** i tasti della pagina Comandi aprono Raycast con ⌘Spazio, scrivono il nome del comando e premono Invio. Se lo apri con un'altra combinazione, cambiala nei tasti. Serve Raycast in inglese.

Le scorciatoie di Word, Excel, PowerPoint, Pages, Numbers e Keynote vengono dalle guide di Microsoft e Apple. Come quasi tutte le altre, **non sono ancora state provate nei programmi**.

### Per un programma che non c'è
Aprilo sul Mac: nella barra compare **＋ Profilo per …**. Toccalo e scegli che tipo di programma è:

| Modello | Parte da |
|---|---|
| Solo comandi comuni | – |
| Documenti | Word |
| Foglio di calcolo | Excel |
| Presentazioni | PowerPoint |
| CAD 2D a comandi | CADCraft (comandi scritti, come in AutoCAD) |
| CAD 3D | SolidCraft |
| Fotoritocco | Photoshop |
| Disegno vettoriale | Illustrator |
| Montaggio video | DaVinci Resolve |
| Browser | Chrome |
| Musica e video | VLC |

Gli stessi modelli sono nel configuratore, alla voce **➕ Nuovo profilo**. Per partire da zero: [capitolo 3](#3-creare-e-modificare-i-profili).

**Un profilo nuovo non è mai vuoto.** Contiene sempre le scorciatoie comuni a quasi tutti i programmi: nuovo, apri, salva, salva con nome, chiudi finestra, annulla, ripeti, taglia, copia, incolla, seleziona tutto, cerca, stampa, impostazioni, esci. Con un modello le trovi nella pagina **Comuni**. Anche i tasti fisici sono già pronti: copia, incolla, annulla, salva, cerca, play e il volume sulla manopola.

Un modello è un punto di partenza: ogni programma ha le sue scorciatoie. Provale e correggi quelle sbagliate.

### Ordine dell'elenco
In **☰** tocca un profilo per usarlo. **Tienilo premuto mezzo secondo** per passare anche al suo programma sul Mac: se è aperto viene davanti, se è chiuso si apre.

Vengono prima i profili fissati con 📌 (massimo 8), poi tutti gli altri in ordine alfabetico.

### Più profili per lo stesso programma
Un profilo è una **raccolta di scorciatoie**. Lo stesso programma può averne più di una: per esempio "Word" per le lettere e "Word tesi" per i testi lunghi, tutte e due collegate a Word. La pulsantiera non cambia mai raccolta da sola.

Ogni raccolta ha fino a 6 pagine. Se i comandi servono insieme, bastano le pagine; se servono per lavori diversi, meglio due raccolte.

- Se stai già usando uno dei due, resta quello.
- Se sei su un altro profilo, **"Passa a …"** propone il primo dell'elenco. L'altro si sceglie da **☰**.

### Dove trovare altre scorciatoie
Il posto più sicuro è **la barra dei menu del programma**: accanto a ogni comando c'è la scorciatoia giusta per la tua versione e la tua lingua. Per il resto:

| Sito o app | Che cosa offre |
|---|---|
| [Apple](https://support.apple.com/it-it/102650) | scorciatoie ufficiali del Mac, in italiano, con rimandi a molte app Apple |
| [KeyClu](https://sergii.tatarenkov.name/keyclu/support/) | app gratuita per Mac: mostra le scorciatoie del programma che hai davanti |
| [DefKey](https://defkey.com/) | catalogo di oltre 2.400 programmi, in inglese |
| [UseTheKeyboard](https://usethekeyboard.com/) | app per Mac, programmi Windows e siti, in inglese |
| [KeyCombiner](https://keycombiner.com/collections/) | raccolte pubbliche con ricerca, in inglese |
| [KeyMap](https://github.com/kumardeepak16/keymap) | oltre 60 app, Mac e Windows, dati aperti |
| [Hotkys](https://github.com/solomkinmv/hotkys) | raccolta aperta, consultabile anche da Raycast |

Sono siti di altri, visti il 01/01/2027: BeCockpit non ne controlla i contenuti. Una scorciatoia trovata lì può valere per un'altra versione o per la tastiera americana: provala su un documento di prova.

## 12. Più computer
Una sola pulsantiera può comandare fino a **8 computer**, uno alla volta. Ognuno ha un nome, e si passa dall'uno all'altro con un tocco.

![L'elenco dei computer nelle impostazioni](img/manuale-computer.png)

### Che cosa serve
| Computer | Come si collega | Che cosa funziona |
|---|---|---|
| Un Mac | l'app BeCockpit, con lo stesso token | tutto |
| Un PC Windows, o un Mac senza app | una chiavetta ESP32-S3, una per computer | tasti, testo e volume |
| Un computer vicino al Raspberry, via Bluetooth | un ESP32-C3 sulla USB del Raspberry. Ne comanda **uno solo** | tasti, testo e volume |

### Aggiungere un computer
1. Tieni premuto **☰** per un secondo, scorri fino a **Impostazioni** e poi a **Computer da comandare**.
2. Tocca **➕ Aggiungi un computer**.
3. Scrivi il nome, scegli come si collega e scrivi l'indirizzo.
4. **Salva impostazioni**. Accanto al nome compare "collegato" o "non risponde".

Per un **altro Mac**: installa lì l'app BeCockpit e concedi il permesso Accessibilità. Poi serve il token. Sul Mac che funziona già, apri il menu di BeCockpit e scegli **Copia il token per un altro Mac**. Sull'altro premi **Imposta token…** e incollalo. È come una password.

Per un **PC**: [come si prepara la scheda](USO-SU-PC.md).

### Passare da uno all'altro
- **Con due computer**, accanto a ☰ ci sono due pulsanti con i nomi.
- **Con tre o più**, c'è il nome di quello in uso. Toccalo e scegli l'altro.
- Nelle impostazioni, **Comanda questo** fa la stessa cosa.
- Se quello in uso non risponde da 10 secondi, si passa da soli al primo dell'elenco che risponde. Un avviso lo dice.

Un tasto premuto per un computer non arriva mai a un altro, e una macro in corso si ferma.

### Da sapere
- Ai computer senza app arrivano solo tasti, testo e volume: niente programma attivo, apertura di programmi o valori veri. Quando comandi un PC Windows, i tasti che non funzionano appaiono spenti e ☰ dice quali profili vanno bene. Leggi anche [che cosa funziona e che cosa no](USO-SU-PC.md).
- I profili sono gli stessi per tutti i computer.
- Il collegamento con OBS è uno solo: resta quello scritto nelle impostazioni, anche se cambi computer.
- **Bluetooth:** con i Mac è una riserva quando manca la rete, e ogni Mac va abbinato una volta al Raspberry, come spiegato qui sotto. La pulsantiera lo usa solo con il Mac in uso. I PC usano il Bluetooth solo con il C3.

### Abbinare un Mac via Bluetooth
Serve il Raspberry: con Docker il pulsante non c'è. La prima volta Mac e Raspberry devono essere sulla stessa rete, con l'app BeCockpit aperta e il Bluetooth del Mac acceso. Si può fare dal display, dalla finestra dell'app o da qualsiasi browser.

1. In **Impostazioni > Computer da comandare**, sotto il nome del Mac, tocca **Abbina Bluetooth**.
2. Sul Mac si aprono da sole le impostazioni Bluetooth. Lasciale aperte: solo così il Mac si fa trovare. Se non si aprono, aprile tu.
3. Dopo qualche secondo compare un numero di 6 cifre, sulla pulsantiera e sul Mac.
4. Se è lo **stesso numero**, tocca **È uguale** e conferma anche sul Mac. Se è diverso, tocca **È diverso**: non si abbina niente.

Alla fine accanto al Mac si legge "Bluetooth abbinato". **Dimentica** toglie l'abbinamento dal Raspberry; toglilo anche dal Mac, in Impostazioni di Sistema > Bluetooth.

## 13. Riavviare o spegnere il Raspberry
Tieni premuto **☰** per un secondo e scorri fino a **Riavvia o spegni**. Ogni pulsante chiede conferma.

| Pulsante | Che cosa fa |
|---|---|
| **Riavvia pulsantiera** | riavvia solo il programma, in pochi secondi. Provalo per primo se qualcosa si blocca |
| **Riavvia Raspberry** | riavvia tutto il dispositivo, in uno o due minuti |
| **Spegni Raspberry** | da usare prima di togliere la corrente. Aspetta che la spia verde smetta di lampeggiare |

Per riaccenderlo dopo lo spegnimento, stacca e riattacca l'alimentazione. Non togliere la corrente a dispositivo acceso: la microSD può rovinarsi.

I pulsanti compaiono solo con il Raspberry. Se premendoli esce "Il Raspberry non lo permette", esegui di nuovo `install.sh`. Con Docker il server si riavvia dal Mac.

## 14. Aggiornare BeCockpit
Quando esce una versione nuova, su ☰ compare un **pallino azzurro** e nell'elenco dei profili una tessera azzurra con il numero. Nessuna finestra ti interrompe e **niente si installa da solo**.

| Dove | Come si aggiorna |
|---|---|
| **Raspberry** | ☰ > tessera azzurra, poi conferma |
| **Docker** | allo stesso modo |
| **App per Mac** | si scarica a mano: **Scarica la versione…** nella finestra o nel menu dell'app |
| **Add-on per Blender** | si scarica a mano, dalla stessa pagina dell'app |

Aggiorna insieme la pulsantiera e l'app, così vanno d'accordo.

Che cosa succede quando tocchi **Aggiorna**:

1. BeCockpit scarica il file da GitHub e controlla che sia integro.
2. Lo prova **prima** di installarlo, con la pulsantiera ancora in funzione.
3. Mette da parte la versione di adesso, i profili e le impostazioni, e avvia quella nuova. La pulsantiera si ferma per pochi secondi, al massimo circa un minuto.
4. Se la versione nuova non parte, **torna da sola quella di prima**.

Non togliere la corrente mentre aggiorna. Durante una registrazione o una diretta con OBS l'aggiornamento non parte.

Tieni premuto **☰** e scorri fino ad **Aggiornamenti** per vedere la versione installata o premere **Controlla ora**.

### Aggiornare il sistema del Raspberry
È un'altra cosa: riguarda Raspberry Pi OS, cioè sicurezza, browser e Bluetooth. Nella configurazione, **Aggiornamento del sistema > Controlla ora**, poi **Installa**. Da terminale: `becockpit sistema`.

- Cerca da solo una volta a settimana, ma **non installa mai da solo**.
- Prima controlla alimentazione, spazio e disco, e salva una copia di profili e impostazioni. Se qualcosa non va, si ferma senza toccare niente.
- Dura da pochi minuti a mezz'ora. Puoi chiudere la pagina: il Raspberry va avanti da solo. **Non togliere la corrente** e non farlo durante una diretta.
- Alla fine controlla che BeCockpit risponda, e dice se serve un riavvio. Se si è interrotto, riprova: riparte da dove era rimasto.
- A differenza di BeCockpit, il sistema **non torna da solo alla versione di prima**. Ogni tanto fai una copia completa della microSD, con la scheda nel computer.
- Con Docker questa sezione non c'è: il sistema è quello del computer che lo ospita.

**Privacy.** Una volta al giorno BeCockpit chiede a GitHub il numero dell'ultima versione. Non invia nulla di tuo; come ogni sito, GitHub vede il tuo indirizzo Internet. Per spegnere il controllo: Impostazioni > **Avviso di nuove versioni**, e nel menu dell'app **Avvisa delle nuove versioni**.

## 15. Dal terminale (facoltativo)
Per usare BeCockpit il terminale non serve. È comodo quando il Raspberry non ha lo schermo, o per cercare un guasto. Dal Mac apri il Terminale ed entra nel Raspberry, con il tuo utente:

    ssh utente@becockpit.local

Poi scrivi `becockpit`: compare l'elenco. Con Docker si scrive sul computer dove gira Docker, dalla cartella `software`, `./becockpit`.

      becockpit stato                  tutto in un colpo d'occhio
      becockpit pin                    indirizzo e PIN per entrare
      becockpit pin nuovo              cambia il PIN e fa uscire tutti i dispositivi   [R]
      becockpit token                  token da copiare nell'app per Mac (è segreto)

      becockpit wifi                   rete in uso                                     [R]
      becockpit wifi elenco            reti che si vedono                              [R]
      becockpit wifi collega NOME      cambia rete, chiede la password                 [R]

      becockpit computer               i computer da comandare (computer NOME: passa a quello)
      becockpit bluetooth              la riserva verso i Mac                         [R]
      becockpit bluetooth cerca        controlla se il Mac si vede                     [R]
      becockpit bluetooth abbina       abbina il Mac in uso (o: abbina NOME)           [R]
      becockpit bluetooth conferma | annulla | dimentica                               [R]
      becockpit collegamento auto      rete, e Bluetooth di riserva (o: rete, bluetooth)  [R]

      becockpit c3                     la tastiera Bluetooth per i PC                  [R]
      becockpit c3 accendi | spegni | abbina | dimentica                               [R]

      becockpit schermo                schermo collegato?                              [R]
      becockpit schermo spegni         ferma la pagina sul display: senza schermo scalda di meno  [R]
      becockpit schermo accendi        la fa ripartire (succede anche al riavvio)      [R]

      becockpit disco                  salute di microSD o SSD                         [R]
      becockpit disco prova            la legge tutta, senza scrivere: alcuni minuti   [R]

      becockpit copie                  copie automatiche dei profili
      becockpit copie salva > FILE     scrive tutti i profili in un file
      becockpit copie ripristina NOME  torna a una copia

      becockpit aggiorna               cerca una versione nuova
      becockpit aggiorna installa      la installa
      becockpit sistema                aggiornamenti di Raspberry Pi OS                [R]
      becockpit sistema controlla      li cerca adesso                                 [R]
      becockpit sistema installa       li installa, poi dice se serve un riavvio       [R]

      becockpit log                    ultimi messaggi (log segui: in diretta)
      becockpit riavvia                riavvia solo il programma
      becockpit riavvia raspberry      riavvia tutto                                   [R]
      becockpit spegni                 spegne il Raspberry                             [R]

    [R] = solo sul Raspberry, non nel container

- **Senza schermo, per entrare dal browser:** `becockpit pin` mostra indirizzo e PIN.
- **Salute del disco:** `becockpit disco` controlla errori e spazio di microSD o SSD. Le microSD non dicono quanto sono consumate; gli SSD sì, con `sudo apt install smartmontools`. `becockpit disco prova` legge tutto il disco, senza scrivere: ci mette alcuni minuti.
- PIN e token sono segreti: non incollarli in chat, email o richieste di aiuto. `becockpit stato` non li mostra mai.
- I comandi che spengono, riavviano o cambiano qualcosa di importante chiedono conferma.
- `becockpit wifi collega` interrompe il collegamento ssh: la pulsantiera passa all'altra rete.

**Anche dalla pagina web.** In fondo alla configurazione apri **Terminale**: i comandi più usati sono pulsanti, gli altri si scrivono. Funziona dal display e con un indirizzo `https`. Con un indirizzo `https` c'è anche nella finestra Cockpit dell'app per Mac. Per abbinare un Mac scrivi `bluetooth abbina`, confronta il numero e scrivi `bluetooth conferma`. Token, PIN e cambio di Wi-Fi restano solo in ssh. Si spegne in Impostazioni > Terminale nella configurazione.

**Si fanno una volta sola**, dalla cartella `software`: installare (`./install.sh`), schermata d'avvio (`./splash/installa.sh`), HTTPS (`./https/installa.sh`). Sono spiegati nel [manuale d'installazione](MANUALE-INSTALLAZIONE.md).
