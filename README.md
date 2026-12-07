# Sensore Rotante

Strumenti Python per analizzare i dati raccolti con il sensore rotante e confrontarli con quelli acquisiti dalla stessa versione del sensore senza capacità di rotazione.

## Requisiti

- Python 3.10 o successivo
- Dipendenze elencate in `requirements.txt`

Installazione:

```bash
python -m pip install -r requirements.txt
```

## Preparare i dati localmente

Le cartelle `data/` e `reports/` vengono create automaticamente dal primo script eseguito e non sono incluse nel repository. Dopo il primo avvio, copia i CSV in `data/`, mantenendo le sottocartelle degli esperimenti, poi rilancia l'analisi. I dati e i risultati restano locali: `.gitignore` esclude entrambe le cartelle da Git.

## Comandi

Dalla cartella principale del progetto:

```bash
# Serie temporali, riepiloghi e confronti automatici
python data_analysis.py

# Grafici polari: la variabile deve essere scelta esplicitamente
python polar_plot.py --variable PM2.5

# Abbinamento manuale tra sensore non rotante e un CSV normale con Degree costante
python confronta_non_rotante.py \
  --sensore-non-rotante "data/percorso/prova_non_rotante.csv" \
  --fixed "data/percorso/prova_rotante_fissa.CSV"
```

Per confrontare il file non rotante con più misure normali, ripetere `--fixed "percorso.csv"`. I percorsi relativi sono risolti dalla cartella del progetto. Per cambiare la destinazione dei risultati, aggiungere `--output CARTELLA`.

Le variabili polari disponibili sono `PM1`, `PM2.5`, `PM4`, `PM10`, `VOC`, `NOX`, `RH` e `T`. I grafici polari richiedono almeno tre coppie valide e tre angoli distinti; i file senza `Degree` o con angolo costante vengono saltati.

## Come leggere un grafico polare

Ogni punto rappresenta una riga del CSV con valori validi per `Degree` e per la variabile scelta. L'angolo del punto è l'orientamento del sensore: 0° è in alto; con `CW` gli angoli aumentano in senso orario, con `CCW` in senso antiorario. La distanza dal centro rappresenta il valore misurato e il colore ripete lo stesso valore (viola per i valori più bassi, giallo per quelli più alti). I punti non vengono mediati né collegati: misure ripetute allo stesso angolo possono sovrapporsi o disporsi lungo la stessa direzione.

Il raggio rappresenta una misura, non una distanza fisica: il grafico mostra come varia la misura con l'orientamento. Le scale radiali e cromatiche sono automatiche per ogni figura; controllale prima di confrontare grafici diversi.

## Analisi incluse

- Serie temporali di PM1, PM2.5, PM4, PM10, VOC, NOX, umidità e temperatura.
- Riepiloghi per file e per esperimento.
- Confronti automatici con i file a `Degree` costante presenti nello stesso esperimento.
- Confronti manuali del profilo PM e delle medie tra un file del sensore non rotante e uno o più riferimenti a `Degree` costante.
- Grafici polari per una variabile scelta da riga di comando.

I CSV della stessa versione del sensore senza rotazione possono usare intestazioni differenti. Il codice armonizza `VOCi`→`VOC`, `NOXi`→`NOX`, `RHPM`→`RH` e `TPM`→`T`.

## Crediti

Progetto realizzato in collaborazione con l'[Istituto di Tecnologie e Intelligenza Ambientale (ITIAm)](https://www.cnr.it/it/istituto/046/istituto-di-tecnologie-e-intelligenza-ambientale-itiam).

