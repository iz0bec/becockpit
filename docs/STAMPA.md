# Stampa: file STL

Un file per pezzo in `export/stl/`, già orientato per il piatto. Materiale PETG. Gli STL non contengono impostazioni.

| File | Pezzo | Copie | Pareti / riempimento |
|---|---|---|---|
| guscio-sinistro.stl | Guscio superiore sinistro | 1 | 3 / 20% |
| guscio-destro.stl | Guscio superiore destro | 1 | 3 / 20% |
| fondo-sinistro.stl | Fondo sinistro | 1 | 3 / 25% |
| fondo-destro.stl | Fondo destro | 1 | 3 / 25% |
| fermo-display-x4.stl | Fermo del display | **4** | 3 / 60% |
| sportellino-usb-lan.stl | Sportellino USB/LAN | 1 | 3 / 30% |
| sportellino-hdmi.stl | Sportellino HDMI | 1 | 3 / 30% |

Supporti: i 3MF li attivano su guscio superiore e fondo; in Bambu Studio vanno impostati a mano per gli STL. Manopola e pulsante sono da acquistare. I copritasti si comprano oppure si stampano, come qui sotto.

`guscio-sinistro.stl` ha 14 spigoli condivisi da 4 facce (nessun foro): se Bambu Studio segnala spigoli non-manifold, controllare l'anteprima degli strati.

## Copritasti MX (facoltativi)
Sei tasti in un file solo, in tre misure: cambia soltanto la fessura a croce che si infila nello switch. Quella giusta dipende dalla stampante e dal materiale.

1. Stampa prima `prova-incastro-mx.stl`: tre incastri, segnati con 1, 2 e 3 puntini.
2. Provali su uno switch. Va bene quello che entra a mano e non si sfila da solo; non forzare, lo switch può rompersi.
3. Stampa **un solo** file tra i tre, quello con la stessa misura.

| File | Puntini sulla prova | Fessure della croce |
|---|---|---|
| tasti-mx-x6-A.stl | 1 | 1,17 e 1,35 mm, la più stretta |
| tasti-mx-x6-B.stl | 2 | 1,25 e 1,43 mm |
| tasti-mx-x6-C.stl | 3 | 1,33 e 1,51 mm, la più larga |

## Rimedi provvisori (facoltativi)
Pezzi fatti dall'autore per andare avanti con il montaggio. Non fanno parte del case definitivo.

| File | A che cosa serve |
|---|---|
| finta-x1201.stl | piastra con quattro colonnine, 85 x 106,6 x 6,6 mm: occupa il posto della scheda X1201 finché non arriva. È solo plastica: **non alimenta nulla** e non sostituisce la scheda |
| spessorini-flat-pi5.stl | quattro linguette per il cavo piatto del Pi 5, da 0,20, 0,28, 0,36 e 0,44 mm (da 1 a 4 puntini). Usa la più sottile che tiene fermo il cavo, a dispositivo spento e **senza forzare** il connettore |
| ponticello-flat-pi5.stl | muretto che si avvita al foro del Pi 5 vicino alla presa di rete e tiene fermo il cavo piatto con una fascetta larga 2,5 mm. Solo per il connettore **più vicino alla presa di rete**. Toglie lo sforzo dal connettore, **non sostituisce il fermo**. 4 pareti, 100%, senza supporti. Quote dal disegno ufficiale Raspberry. **Ancora da provare** |
| prova-fori-cornicetta.stl | la stessa cornicetta alta 0,6 mm, per controllare i fori **sul tavolo**, prima di stampare quella vera |
| cornicetta-display-hdmi.stl | adatta alla sede del display uno schermo HDMI da 7" con pannello 165 x 100 mm e fori 157 x 116 mm. Fuori è come il vetro del Luckfox: usa i quattro fermi originali. Lo schermo si avvita alle linguette con viti M2,5 x 6 e le quattro rondelle incluse. 4 pareti, 60%, con supporti sotto le linguette. **Ancora da provare** |
| fermo-display-dritto-x3.stl | tre fermi per uno schermo diverso, largo circa 162 mm: parte avvitata da 3 mm, poi gradino di 5 mm oltre le colonnine (9 mm dalla cornice) e battuta a 20 mm dalla vite, che lo centra in larghezza. Viti M2,5 x 6, le stesse dei fermi normali. 3 pareti, 60%, di fianco, senza supporti. **Ancora da provare** |
| fermo-display-angolo-L.stl | fermo a L per l'angolo in alto a sinistra, visto da dietro, dove ci sono le prese HDMI e USB: sale di 30 mm piatto, poi 30 mm in orizzontale come i fermi dritti. Vite M2,5 x 6. 3 pareti, 60%, **con supporti** sotto la punta. **Ancora da provare** |

## Scatola per l'ESP32-C3 mini (facoltativa)
`case-c3-mini.stl`: base e coperchio a incastro, 26 x 22 x 12 mm, apertura per la spina USB-C. Per schede da circa 22,6 x 18 mm **senza piedini saldati**: misura la tua prima di stampare. 3 pareti, 30%, senza supporti. **Ancora da provare.**

## Stato
Case stampato e collaudato dall'autore il 01/01/2027. Per copritasti e rimedi provvisori l'esito delle prove non è ancora annotato. La posizione della USB-C della X1201 resta da confermare: far controllare la parte elettrica a una persona qualificata prima dell'uso.
