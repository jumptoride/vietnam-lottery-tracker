# Vietnam Lottery Tracker

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Khmer UI](https://img.shields.io/badge/UI-Khmer-green)
![Docker Ready](https://img.shields.io/badge/Deploy-Docker-informational)
![License](https://img.shields.io/badge/License-MIT-yellow)

កម្មវិធីតាមដានឆ្នោតវៀតណាម ជាភាសាខ្មែរ សម្រាប់មើលលទ្ធផល live, ម៉ោងចេញ, ស្ថានីពេញនិយមនៅកម្ពុជា, watchlist និងតម្រុយលេខ 2 ខ្ទង់ / 3 ខ្ទង់។

## Screenshot

![Vietnam Lottery Tracker Live Board](assets/readme-live-board.png)

ផ្ទាំងខាងលើត្រូវបានរចនាឡើងជាបែប TV broadcast ដោយមានម៉ោងធំខាងឆ្វេង, ថ្ងៃខាងស្ដាំ, តារាង `Miền Nam` 3 ជួរឈរ និងប្រអប់សង្ខេបលេខនៅខាងស្ដាំ។

## Features

- ផ្ទាំង `Live board` បែប TV broadcast
- ម៉ោងធំខាងលើឆ្វេង និងថ្ងៃធំខាងស្ដាំ
- តារាង `Miền Nam` 3 ជួរឈរ ជិតគម្រូ TV
- បង្ហាញ `Miền Nam`, `Miền Trung`, `Miền Bắc` និង `Vietlott Keno`
- បន្ថែមលេខចូល `watchlist` និងតាមដានការត្រូវ
- សង្ខេបតាមស្ថានី និងម៉ោងចេញ
- តម្រុយលេខក្តៅ, លេខជិតខាង និងលេខ 3 ខ្ទង់
- cache/local state សម្រាប់រក្សាប្រវត្តិ និង favorite numbers

## Project Files

- `main.py` application server និង frontend HTML/JS/CSS
- `lottery_state.json` local runtime state
- `Dockerfile` សម្រាប់ Docker deploy
- `Procfile` សម្រាប់ process-based deploy
- `render.yaml` សម្រាប់ Render blueprint deploy

## Run Locally

ត្រូវមាន Python 3.10+ រឺថ្មីជាងនេះ។

```bash
python main.py
```

បើមិនចង់ឲ្យ browser បើកស្វ័យប្រវត្តិ:

```bash
python main.py --no-browser
```

បើចង់ឃើញ JSON dashboard:

```bash
python main.py --dump-json
```

## Environment Variables

- `HOST` default: `0.0.0.0`
- `PORT` default: `8000`
- `LOTTERY_STATE_PATH` optional path for saved local state file

ឧទាហរណ៍:

```bash
HOST=0.0.0.0 PORT=8000 python main.py --no-browser
```

## Deploy

Project នេះអាច deploy បានលើ:

- Render
- Railway
- VPS ដែលគាំទ្រ Docker
- host ណាមួយដែលអាចរត់ `python main.py --no-browser`

### Docker

```bash
docker build -t vietnam-lottery-tracker .
docker run -p 8000:8000 vietnam-lottery-tracker
```

Container image នឹងបង្កើត state file ដោយស្វ័យប្រវត្តិនៅ `/tmp/lottery_state.json` ដូច្នេះមិនចាំបាច់ commit `lottery_state.json` ឡើយ។

### Render

Repo នេះមាន `render.yaml` រួចហើយ ដូច្នេះអាចយកទៅ deploy ជា blueprint បាន។ Health check ត្រូវបានកំណត់ទៅ `/api/dashboard` ហើយ runtime state នឹងរក្សាទុកបណ្ដោះអាសន្ននៅ `/tmp/lottery_state.json`។

## Notes

- App នេះប្រើ Python standard library ជាចម្បង ដូច្នេះ dependency ខាងក្រៅស្ទើរតែមិនមាន
- `lottery_state.json` ត្រូវបានដាក់ក្នុង `.gitignore` ដើម្បីមិន push local state ឡើង GitHub
- តម្រុយ និងការទស្សន៍ទាយគឺជាស្ថិតិជំនួយ មិនមែនការធានាលទ្ធផលទេ

## Push To GitHub

ក្រោយពេលដំឡើង Git នៅលើម៉ាស៊ីន:

```bash
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git push -u origin main
```

## License

MIT
