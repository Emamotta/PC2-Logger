# Integrazione MotecLogGenerator nel logger telemetry GUI

Questa cartella contiene una versione aggiornata del logger GUI che, a fine acquisizione, può convertire automaticamente il CSV in un file MoTeC `.ld` usando `MotecLogGenerator`.

## Cosa fa

- registra telemetria in CSV / JSONL
- permette di scegliere gioco, cartella, nome file e frequenza
- ha pulsanti Start / Stop
- opzionalmente converte il CSV appena registrato in `.ld`

## Requisiti

- Python 3 su Windows
- `carseour` per leggere la shared memory
- clone locale di `MotecLogGenerator`
- dipendenze di `MotecLogGenerator` (`numpy`, ed eventualmente `cantools`, anche se per CSV non dovrebbe servire)

## Installazione rapida

### 1) Installa carseour

```bat
py -m pip install https://github.com/matslindh/carseour/zipball/master
```

### 2) Scarica MotecLogGenerator

```bat
git clone --recursive https://github.com/stevendaniluk/MotecLogGenerator.git
```

Se non hai git:
- scarica il repository come ZIP da GitHub
- estrailo in una cartella, ad esempio `C:\tools\MotecLogGenerator`

### 3) Installa le dipendenze minime

```bat
py -m pip install numpy cantools
```

## Avvio della GUI

```bat
py telemetry_logger_gui_motec.py
```

## Come usarla

1. Seleziona il gioco
2. Scegli la cartella di salvataggio
3. Inserisci il nome file
4. Se vuoi l'export MoTeC, spunta **Converti automaticamente in .ld**
5. Indica il percorso della cartella di `MotecLogGenerator`
6. Premi **Start**
7. Premi **Stop**
8. Se il CSV è valido, la GUI lancerà automaticamente:

```bat
py motec_log_generator.py tuo_file.csv CSV --output tuo_file.ld
```

## Nota importante sul CSV

`MotecLogGenerator` richiede che **la prima colonna del CSV sia il tempo**. Nel nostro logger viene salvata come prima colonna `timestamp_iso`, che non è ideale per il converter.

Per questo la GUI genera automaticamente un secondo CSV compatibile MoTeC, con la prima colonna chiamata `time` e contenente i secondi trascorsi (`time_s`). Questo file viene usato per la conversione `.ld`.

## Output generati

A fine acquisizione puoi trovarti:

- `nomefile_timestamp.csv` -> CSV completo logger
- `nomefile_timestamp.jsonl` -> opzionale
- `nomefile_timestamp_motec.csv` -> CSV compatibile per MotecLogGenerator
- `nomefile_timestamp.ld` -> file finale apribile in MoTeC i2
