# Place Finder

Un agente che cerca locali commerciali in affitto a Berlino, li valuta per il tuo progetto e te li mostra in un'app con mappa. Il primo progetto è uno **studio di pole dance** a Mitte, Prenzlauer Berg e Friedrichshain. Il café arriverà dopo, con un secondo profilo.

È tutto gratis: gira su GitHub Actions, l'app è su GitHub Pages, l'AI è GitHub Models e le notifiche passano da Telegram.

## Cosa fa

Ogni 6 ore l'agente:

1. **Cerca** su Kleinanzeigen (categoria Gewerbeimmobilien, solo affitti) con le parole chiave del profilo, e sul resto del web con una ricerca DuckDuckGo che pesca le pagine di Immowelt, ImmoScout24, wohnglueck, Engel & Völkers e altri.
2. **Filtra** per CAP: tiene solo le zone che ti interessano.
3. **Legge** ogni annuncio nuovo e lo **valuta** da 0 a 100 per il tuo progetto: altezza del soffitto, rumore, metratura, prezzo, cambio di destinazione d'uso. Scrive pro, contro, le domande da fare al proprietario e un messaggio in tedesco per chiedere la visita.
4. **Scarta i doppioni**: lo stesso locale pubblicato su più portali compare una volta sola.
5. **Ti avvisa** su Telegram quando trova qualcosa con punteggio 60 o più.
6. **Aggiorna l'app**.

Se l'AI gratuita non risponde (quota finita o servizio giù), l'agente usa un punteggio a regole e rivaluta quegli annunci con l'AI al giro successivo.

## L'app

- Lista e mappa, con filtri per zona, punteggio, affitto e metratura.
- Il punteggio è un palo che si riempie. Nel dettaglio l'altezza del soffitto è confrontata con il minimo per i pali (2,80 m) e con l'ideale (3,20 m).
- Per ogni annuncio puoi segnare Salvato, Contattato, Visita fissata o Scartato, e aggiungere note. Questi dati restano **nel tuo browser**: non sono pubblici e non si sincronizzano tra dispositivi.
- Si installa sul telefono come un'app: da Safari scegli "Aggiungi a Home", da Chrome "Installa app".

## Mettere online (circa 10 minuti, una volta sola)

1. **Crea il repository** su GitHub, già fatto: `P1ac3_f1nd3r`. Caricaci questi file. Deve essere **pubblico**: con l'account gratuito GitHub Pages funziona solo con i repository pubblici. Gli annunci sono già pubblici sui portali, e le tue note restano nel browser.
2. **Attiva Pages**: *Settings → Pages → Build and deployment → Source: GitHub Actions*.
3. **Attiva le Actions**: nella scheda *Actions*, se te lo chiede, conferma.
4. **Primo giro**: *Actions → Place Finder → Run workflow*. Dopo 3–5 minuti l'app è su `https://giusteat.github.io/P1ac3_f1nd3r/`.

Per l'AI non serve nessuna chiave: il workflow ha già il permesso `models: read` e usa il token automatico di GitHub.

### Notifiche Telegram (facoltative)

1. Su Telegram scrivi a **@BotFather**, manda `/newbot` e segui le istruzioni. Ti dà un *token*.
2. Scrivi un messaggio qualsiasi al tuo bot, poi apri `https://api.telegram.org/bot<TOKEN>/getUpdates` e copia il numero in `"chat":{"id": ...}`.
3. Nel repository: *Settings → Secrets and variables → Actions → New repository secret*. Aggiungi `TELEGRAM_BOT_TOKEN` e `TELEGRAM_CHAT_ID`.

## Cambiare cosa cerca

Tutto è in [`profiles/pole.yaml`](profiles/pole.yaml): CAP, metratura, affitto massimo, parole chiave e i requisiti in linguaggio normale che l'AI usa per dare il punteggio. Modifica il file su GitHub e salva: l'agente usa la versione nuova al giro successivo.

**Per il café**: copia `profiles/pole.yaml` in `profiles/cafe.yaml`, cambia `id`, `name`, metratura, parole chiave (Café, Gastronomie, Gastrofläche…) e requisiti (licenza gastro, cappa, scarico grassi…). Nell'app compare un selettore per passare da un progetto all'altro.

## Impostazioni facoltative

In *Settings → Secrets and variables → Actions → Variables*:

| Variabile | A cosa serve | Predefinito |
| --- | --- | --- |
| `KIEZ_MODEL` | Modello di GitHub Models | `openai/gpt-4.1-mini` |
| `KIEZ_MAX_NEW` | Massimo di annunci nuovi valutati per giro | `25` |

Le quote gratuite di GitHub Models sono di circa 150 richieste al giorno per i modelli piccoli. Con 4 giri al giorno da 25 annunci al massimo resti dentro.

## Lanciarlo sul tuo computer

```bash
pip install -r requirements.txt
python -m pytest -q                       # test
export GITHUB_TOKEN=<un tuo token con permesso models:read>   # facoltativo
python -m agent.main --profile pole       # un giro dell'agente

cd web && npm install && npm run dev      # l'app su http://localhost:5173
```

## Struttura

```
agent/            l'agente (Python)
  sources/        Kleinanzeigen e ricerca web
  analyze.py      valutazione con AI (GitHub Models) o a regole
  geocode.py      coordinate da OpenStreetMap
  main.py         un giro completo
profiles/         cosa cercare, un file per progetto
data/             gli annunci trovati (li scrive l'agente)
web/              l'app (React + Leaflet)
.github/workflows/radar.yml   automazione e pubblicazione
```

## Limiti onesti

- **I portali possono bloccare.** Kleinanzeigen a volte blocca i server di GitHub. In quel caso il giro lo segnala nel log e va avanti con le altre fonti. ImmoScout24 blocca quasi sempre la lettura diretta, quindi i suoi annunci vengono valutati solo da titolo e anteprima della ricerca.
- **L'agente legge solo annunci pubblici**, con pause tra le richieste, per uso privato. Se un portale te lo chiede, rispetta le sue condizioni d'uso.
- **La posizione sulla mappa** è precisa solo quando l'annuncio ha l'indirizzo. Altrimenti il segnaposto (tratteggiato) è al centro del CAP.
- **Il punteggio è un aiuto, non una verità.** Altezza del soffitto, vicini e cambio d'uso vanno sempre verificati alla visita.
