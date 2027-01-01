# BeCockpit: manuale d'uso

Per installarla c'è il [manuale di installazione](MANUALE-INSTALLAZIONE.md), con il confronto tra browser, app per Mac ed ESP32. Tutto insieme, da stampare: [manuale completo in PDF](MANUALE-COMPLETO.pdf).

**Vale allo stesso modo su iPad, tablet, telefono e sul dispositivo con il Raspberry.** Dove qualcosa cambia, è scritto. "Display" indica lo schermo del dispositivo.

Le immagini sono schermate vere dell'interfaccia, riprese con un Mac simulato.

## 1. Le basi
![La pulsantiera con la touch bar](img/touchbar-schermo.png)

- Le **tessere** sono i comandi del programma. Sotto il nome c'è la scorciatoia da tastiera, come promemoria.
- **☰ con un tocco**: elenco dei profili.
- **☰ premuto per un secondo**: configuratore e impostazioni.
- **"Passa a …"**: appare quando sul Mac apri un programma che ha un profilo. Il profilo non cambia mai da solo.
- **☰ arancione**: il programma di questo profilo non è davanti. Se tocchi un tasto, prima ti chiede se aprirlo.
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

**Tasti rapidi.** Nel configuratore sono i posti da "Barra 1" a "Barra 16", diversi per ogni profilo. Se sono vuoti, la barra mostra i tasti fisici da 1 a 5.

## 3. Cambiare un tasto
1. Tieni premuto ☰ per un secondo, oppure apri **Profili…** nell'app per Mac.
2. Scegli il profilo e la pagina, poi tocca il posto da cambiare.
3. Scegli un comando dalla libreria, oppure compila nome, icona, colore e azione.
4. **Salva.**

| Azione | Che cosa fa |
|---|---|
| Scorciatoia | preme una combinazione, per esempio `cmd+shift+t` |
| Testo | scrive un testo dove si trova il cursore |
| App | apre un programma (solo con l'app per Mac) |
| Tasto multimediale | volume, musica, luminosità |
| OBS | scene, audio, registrazione, diretta |
| Profilo | apre un altro profilo |
| **Macro** | più azioni, una dopo l'altra |

Una scorciatoia si può anche registrare: tocca il campo e premi i tasti sulla tastiera.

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

## 5. Le tue icone
![Due tessere con icone personali](img/manuale-icone.png)

1. Nel configuratore scegli un tasto e apri **Icona**.
2. In fondo, sotto **Le tue icone**, premi **Carica PNG**. Puoi sceglierne più di una.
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

## 9. Scrivere dallo schermo
☰ > **Scrivi un testo**: il testo arriva al computer in uso, dove si trova il cursore. Al massimo 300 caratteri.

## 10. Programmi con comandi speciali
| Programma | Che cosa trovi | Stato |
|---|---|---|
| Blender | pad con i gesti: un dito sposta, ruota o scala; due dita girano la vista | pagina Modella confermata nell'uso |
| Logic Pro | mixer, rotelle e trasporto con i valori veri | rotelle confermate nell'uso |
| OBS | scene, mixer, registrazione, diretta con conferma | comandi da provare dal vero |
| Wirecast | inquadrature, messa in onda, registrazione | comandi da provare dal vero |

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

Premiere Pro, After Effects e Lightroom sono nella libreria del configuratore, da aggiungere tasto per tasto.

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

Gli stessi modelli sono nel configuratore, alla voce **➕ Profilo**.

**Un profilo nuovo non è mai vuoto.** Contiene sempre le scorciatoie comuni a quasi tutti i programmi: nuovo, apri, salva, salva con nome, chiudi finestra, annulla, ripeti, taglia, copia, incolla, seleziona tutto, cerca, stampa, impostazioni, esci. Con un modello le trovi nella pagina **Comuni**. Anche i tasti fisici sono già pronti: copia, incolla, annulla, salva, cerca, play e il volume sulla manopola.

Un modello è un punto di partenza: ogni programma ha le sue scorciatoie. Provale e correggi quelle sbagliate.

## 12. Due computer
Con un ESP32 puoi comandare un secondo computer senza installare nulla. Il pulsante accanto a ☰ sceglie chi riceve i tasti. Se il computer in uso non risponde da 10 secondi e l'altro sì, si passa all'altro.

Al secondo computer arrivano solo tasti e testo: niente programma attivo, apertura di programmi o valori veri. Quando comandi un PC Windows, i tasti che non funzionano appaiono spenti e ☰ dice quali profili vanno bene. Leggi anche [che cosa funziona e che cosa no](USO-SU-PC.md).
