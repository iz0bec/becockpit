# BeCockpit per Blender

Una mano sul mouse o sulla penna, l'altra sulla pulsantiera. BeCockpit porta su un iPad, o su un piccolo display costruito da te, un **pad con i gesti** e i comandi che usi di più in Blender.

Non sono solo scorciatoie da tastiera: un add-on collega Blender alla pulsantiera. Così i tasti accesi mostrano lo **stato vero**, per esempio la modalità attiva, e non quello che si spera sia successo.

![Pagina Modella: il pad con i gesti](img/schermata-blender.png)

*Schermate vere dell'interfaccia, riprese con un Blender simulato.*

> **Solo per Mac, per ora.** Le pagine con il pad e l'add-on funzionano con Blender su macOS. Su Windows e Linux non ci sono.

**Usi Blender? Questa parte vuole crescere con te.** L'autore spera che la comunità faccia richieste precise, per renderla più efficace: [come fare](#8-le-tue-richieste).

## 1. Che cosa serve
- Un **Mac** con Blender **4.2 o successivo**. La pagina Scolpisci richiede almeno la 4.3, perché usa i pennelli della libreria Essentials. L'autore ha provato solo la **5.3.1**.
- **BeCockpit**: il server (sul Mac con Docker, oppure su un Raspberry) e l'app per Mac. Si installano con il [manuale di installazione](MANUALE-INSTALLAZIONE.md).
- Uno **schermo touch**: iPad, tablet o il dispositivo BeCockpit. Per girare la vista con due dita serve il multitouch.
- L'**add-on** per Blender, qui sotto.

## 2. L'add-on
### Installarlo
1. Scarica `becockpit-blender.zip` dalla pagina [Releases](https://github.com/iz0bec/becockpit/releases/latest). Non aprire lo zip.
2. Trascinalo dentro la finestra di Blender e conferma, lasciandolo attivo.
3. Apri l'app BeCockpit sul Mac e scegli il profilo **Blender** sulla pulsantiera.

In alternativa: Preferenze di Blender > **Get Extensions** > menu in alto a destra > **Install from Disk**.

Non c'è niente da configurare: l'add-on trova l'app da solo, e si ricollega se chiudi e riapri uno dei due programmi.

### Che cosa fa, e che cosa no
| Fa | Non fa |
|---|---|
| parla solo con l'app BeCockpit **sullo stesso Mac** | non apre collegamenti in rete |
| esegue solo i comandi di un **elenco fisso** | non esegue codice ricevuto da fuori |
| legge modalità, nome, posizione, rotazione e scala dell'oggetto attivo, pennello, fotogrammi e impostazioni della vista | non legge né invia i tuoi file |
| lavora con una vista 3D aperta; se sono più di una, usa la più grande | non aggiunge pannelli a Blender |

L'app passa questi dati alla tua pulsantiera, nella rete di casa. Nessun cloud e nessun account.

È software libero (GPL 3.0 o successiva): il [codice](https://github.com/iz0bec/becockpit/blob/main/software/blender/becockpit/__init__.py) è un solo file, da leggere quando vuoi.

### Aggiornarlo o toglierlo
Non si aggiorna da solo: installa il nuovo zip nello stesso modo e riavvia Blender. Se la pulsantiera scrive **"Aggiorna il componente BeCockpit in Blender"**, è il momento di farlo.

Per toglierlo: Preferenze > **Add-ons**, cerca BeCockpit e disattivalo o disinstallalo.

## 3. Modella
La pagina principale. A sinistra scegli lo strumento, al centro lavori con il dito, a destra blocchi un asse.

| Gesto sul pad | Che cosa fa |
|---|---|
| un dito | **sposta, ruota o scala**, secondo lo strumento scelto |
| un dito, con **Vista** | gira attorno al modello |
| due dita | gira la vista, con qualunque strumento |
| pizzico | avvicina o allontana |
| doppio tocco | inquadra la selezione |

- **Sposta**: l'oggetto segue il dito, visto da dove lo guardi.
- **Ruota**: il dito gira attorno al centro del pad.
- **Scala**: verso l'alto o a destra ingrandisce, verso il basso o a sinistra rimpicciolisce.
- **X, Y, Z**: limitano il gesto a un asse. Un secondo tocco lo libera.
- **Vertici, Spigoli, Facce**: un tocco solo, anche partendo da Oggetto: in Modifica ci entra da sola.
- In basso: Annulla, Ripeti, Tutto / niente, Inquadra, Raggi X, Snap.

Un gesto continuo vale **un solo Annulla**, non cento.

![Pagina Modella in modalità Modifica](img/blender-modifica.png)

In **Modifica** compaiono due tasti in più. **Estrudi** prepara l'estrusione: poi trascini sul pad e la faccia esce lungo la sua **normale**.

### Esempio: una faccia da estrudere
1. Tocca **Facce** e scegli la faccia in Blender, con il mouse.
2. Tocca **Estrudi** e trascina sul pad fino all'altezza giusta.
3. Tocca **Scala** e trascina verso il basso, per stringerla.
4. Gira la vista con due dita per controllare. Non va? **Annulla**.

## 4. Scolpisci
![Pagina Scolpisci: pennelli, dimensione e forza](img/blender-scolpisci.png)

Si scolpisce in Blender, con penna o mouse. La pulsantiera fa il resto con l'altra mano:

- **10 pennelli** a un tocco: Disegna, Argilla, Afferra, Liscia, Piega, Gonfia, Tira, Raschia, Appiattisci, Maschera. Il primo tocco entra da solo in Scultura.
- **Dimensione** e **Forza** con due slider, che seguono anche le modifiche fatte in Blender.
- il **pad** gira la vista con un dito e fa lo zoom con il pizzico.
- **Scava** inverte il pennello. Ci sono anche **Simmetria X**, **Via maschera**, Annulla e Ripeti.

## 5. Vista e Anima
![Pagina Vista](img/blender-vista.png)

**Vista**: fili, solido, materiale o anteprima; fronte, destra, alto, camera; prospettiva o ortogonale; modifica proporzionale e overlay. **Lancia render** avvia il render dell'immagine, se nella scena c'è una camera.

![Pagina Anima](img/blender-anima.png)

**Anima**: fotogramma attuale in grande, barra da trascinare e rotella per spostarsi un fotogramma alla volta. Poi play, chiave prima e dopo, **Inserisci chiave** (posizione, rotazione e scala, in modalità Oggetto) e **Chiave auto**.

## 6. Strumenti e touch bar
La pagina **Strumenti** contiene normali scorciatoie di Blender, come Inset, Bevel e Loop cut. Qui puoi cambiare i tasti, aggiungerne altri e creare macro, come spiega il [manuale d'uso](MANUALE-USO.md). Le quattro pagine speciali invece sono fisse, per ora.

Le scorciatoie sono quelle predefinite di Blender: se hai cambiato la tua keymap, adattale.

## 7. Se qualcosa non va
| Che cosa vedi | Che cosa fare |
|---|---|
| "Blender non è ancora collegato" | apri Blender e l'app BeCockpit sullo stesso Mac; controlla che l'add-on sia attivo |
| "Aggiorna il componente BeCockpit in Blender" | installa lo zip della stessa versione dell'app |
| "serve una vista 3D aperta" | apri una 3D Viewport in Blender |
| "seleziona prima una mesh" | l'oggetto attivo non è una mesh |
| Due Blender aperti | la pulsantiera comanda l'ultimo che si è collegato |

### A che punto è
| Parte | Stato |
|---|---|
| Pad della pagina Modella | confermato nell'uso dall'autore |
| Scolpisci, Vista, Anima | provate in Blender 5.3.1, in una sessione di prova; non ancora nel lavoro di tutti i giorni |
| Scorciatoie della pagina Strumenti | da provare |
| Mac con chip Intel | mai provato |
| Windows e Linux | non disponibile |

## 8. Le tue richieste
BeCockpit per Blender è nato dalle abitudini di una persona sola. Chi modella, scolpisce o anima ogni giorno sa molto meglio che cosa serve davvero. **L'autore spera che la comunità faccia richieste specifiche**, per rendere questo strumento sempre più efficace.

**Le richieste si fanno su GitHub**: [apri una richiesta per Blender](https://github.com/iz0bec/becockpit/issues/new?template=blender.yml). Serve un account GitHub gratuito.

Una richiesta aiuta di più quando racconta un lavoro vero:

- **che cosa stai facendo**, per esempio retopology, UV, rigging o scultura;
- **quale gesto o comando** ripeti più spesso, e quante volte;
- **come lo vorresti**: un tasto, uno slider, una rotella o un gesto sul pad.

> Esempio: "Nella retopology passo di continuo da Vertici a Spigoli e uso Merge. Vorrei Merge sempre visibile nella pagina Modella."

Vanno benissimo anche gli errori trovati e le prove su altre versioni di Blender. Le richieste sono pubbliche: non metterci PIN, token o dati personali.

*Blender è un nome di Blender Foundation, che non ha alcun rapporto con questo progetto. L'add-on non è nel catalogo ufficiale delle estensioni.*
