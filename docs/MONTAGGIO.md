# Montaggio del case

**Case stampato e collaudato dall'autore.** Tasti, manopola e X1201 con le batterie sono ancora da montare: vedi i punti aperti qui sotto.

## Punti aperti di sicurezza
- La posizione della USB-C sulla X1201 e i 4 mm sotto la scheda sono ipotesi: misurare prima di stampare.
- Le asole sopra il Pi lasciano entrare liquidi e graffette.
- Il PETG non è autoestinguente e le temperature nel case non sono state misurate.
- Alimentare solo dalla USB-C della X1201, mai da quella del Pi. Mai 5 V sui GPIO.
- L'elenco può non essere completo: far controllare il progetto a una persona qualificata.

## Attrezzi

- Stampante 3D Bambu P1S
- Cacciaviti a croce PH0 e PH1
- Saldatore e stagno
- Spelafili
- Calibro
- Multimetro
- Chiave o pinza per i dadi

## Prima di iniziare

### Controlla le misure col calibro
Alcune quote del modello sono stimate.  
Misura bordo del display, presa USB-C e microSD.  
Se differiscono, correggi il modello prima di stampare.  
Controlla anche l'altezza di Pi + X1201.

### Prova i pezzi fuori dal case
Collega display, Pi 5 e X1201 sul tavolo.  
Verifica immagine e tocco.  
Non applicare corrente alla USB-C del Pi.

## Passi

### 1. Incolla i due gusci
Prova prima a secco il labbro e la sede.  
Poco collante, poi allinea la faccia inclinata.  
Lascia asciugare.

### 2. Appoggia il display nel bordo
Guscio capovolto su un panno morbido.  
Togli la pellicola esterna.  
Vetro verso la finestra, senza forzare.

### 3. Avvita i quattro fermi
Viti M2,5 × 6.  
A sinistra inclina il cacciavite: c'è una colonnina vicina.  
Stringi appena: il vetro non va schiacciato.

### 4. Inserisci i sei tasti MX
Da fuori, finché le alette scattano.  
Poi monta i copritasti, comprati o [stampati](STAMPA.md).

### 5. Monta il rotary
Corpo da dentro, albero verso fuori.  
Fissa il dado, poi infila la manopola.

### 6. Monta il pulsante di accensione
Deve essere momentaneo, non a scatto.  
Stringi il dado da dentro.

### 7. Fissa la presa USB-C
Da fuori, sul retro, con viti M3 e dadi.  
Usa una presa adatta a 5 A con fili CC.

### 8. Salda tasti e rotary
Tutto spento, senza celle.  
Tasti: GPIO 17, 27, 22, 23, 24, 25 (pin 11, 13, 15, 16, 18, 22).  
Rotary: A GPIO5 (29), B GPIO13 (33), pressione GPIO26 (37).  
Comune a GND (pin 39). Mai 5 V sui GPIO.  
Modulo KY-040: il + va a 3,3 V.  
Schema: [schema-collegamenti.svg](img/schema-collegamenti.svg).

### 9. Fissa Pi e X1201 al fondo
Monta prima dissipatore e X1201 sotto il Pi.  
Viti M2,5 × 10 da sotto.  
Stringi piano: sotto la testa c'è poco materiale.

### 10. Collega tutti i cavi
Cavo DSI al display (ed eventuali 5 V/GND).  
Fili ai GPIO.  
Presa del pannello alla USB-C della X1201.  
Pulsante: vedi il passo successivo.

### 11. Collega il pulsante alla X1201
Trova l'XH2.54 del pulsante esterno dalla serigrafia o dallo schema Geekworm.  
Mai una presa 5 V in/out: la spina è identica e il pulsante metterebbe i 5 V in corto.  
Prima di collegarlo, con la scheda alimentata (celle inserite correttamente), misura i due pin: non devi leggere l'alimentazione a 5 V.  
Confronta il valore atteso con la documentazione della scheda.  
Dove va ogni filo: [schema elettrico](SCHEMA-ELETTRICO.md).  
Poi spegni, scollega, togli le celle e inserisci la spina.

### 12. Sistema la prolunga microSD
Presa nella fessura destra, sulla mensola.  
Fissala con biadesivo o fascetta.  
L'altra estremità va nello slot del Pi.  
Non piegare a spigolo il cavo piatto.

### 13. Inserisci le celle 18650
Solo 18650 non protette a testa piatta, max 65,3 × 18,5 mm.  
Mai LiFePO4. Per una LiPo esterna: [schema elettrico](SCHEMA-ELETTRICO.md).  
Una cella invertita o in corto può incendiarsi.  
Controlla + e − sulla scheda, due volte.  
Non usare celle ammaccate o diverse tra loro.  
Controlla che nessun filo nudo tocchi le schede.

### 14. Chiudi il fondo sinistro
Accompagna i cavi senza pizzicarli.  
Viti M3 × 8, senza forzare.

### 15. Chiudi il fondo destro
Stesse viti M3 × 8.

### 16. Applica gli adesivi
Pulisci i due incavi: sotto il fondo e sul retro.  
Sotto, centra l'adesivo a cavallo delle due metà.  
Dietro, a destra delle feritoie, sopra la presa USB-C.  
Non coprire asole o sportellini.

### 17. Incolla i sei piedini
Uno in ogni sede rotonda sotto il fondo.  
Devono sporgere almeno 4 mm oltre la sede.  
Servono a far entrare aria dalle asole del fondo.  
Controlla che il case non traballi.

### 18. Aggancia gli sportellini
Premi finché scattano.

### 19. Prima accensione sorvegliata
Controlla che le celle siano già inserite, poi collega l'alimentatore alla presa del case.  
Premi il pulsante e prova schermo, tasti e tocco.  
Se senti odore o le celle scaldano, scollega.  
Controlla la temperatura del Pi: il dissipatore è passivo.

### 20. Per cambiare le celle
Spegni il Raspberry.  
Scollega l'alimentatore.  
Apri il fondo sinistro.  
Controlla la polarità + e − prima di richiudere.
