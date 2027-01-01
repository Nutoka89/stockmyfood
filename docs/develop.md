<p align="right"><a href="../README.md">Start page</a> · <b>English</b> · <a href="develop.de.md">Deutsch</a></p>

# How StockMyFood is built

- One installation is one household, with its own SQLite database and its own secret key in the `data` volume. Households share nothing, so no query can mix them up. To run a second household, start a second installation.
- **Owners** invite people, change roles and rename the household. **Members** use the stock. At least one owner always remains.
- Every page needs a login unless its view says otherwise or the household does without, see `household/access.py`. `AccessTest` fails for a new page until someone decides who may open it.
- New barcodes are looked up once at [Open Food Facts](https://world.openfoodfacts.org) (data under ODbL, pictures under CC BY-SA). Only the barcode is sent, unless someone adds a product there. The answers are kept in a table of their own.
- While scanning, the camera picture stays on the phone, where [zxing-wasm](https://github.com/Sec-ant/zxing-wasm) (MIT) reads the barcode.
- `assistant/claude.py` is the only module that talks to the service behind it, through the official SDK. Everything else hands it texts and pictures and gets JSON in a fixed format, so another model, for example one running at home, can take its place.
- Views report what has happened with `note()` from `log/record.py`. An entry of the log only holds the event and its values, and `log/texts.py` builds the sentence in the language of whoever reads it. Keys, passwords and the secret parts of links never belong in there.
- `stock/remote.py` is the interface for Home Assistant under `/api/v1/`. A key counts there instead of a login. The integration is updated separately, so fields may be added but never disappear.
- Python with Django, no JavaScript framework. Code and texts are in English, `locale` holds the German and French translations.

## Branches

- `main` is the released version, the one to install.
- `dev` is where new things come together and are tested. Pull requests go there. When it has proven itself, it is merged into `main`.

To try out what is new, best on a separate installation, because going back after an update is only possible with a backup:

```sh
git clone -b dev https://github.com/nutoka89/stockmyfood.git stockmyfood-dev
```

Test versions are published from `dev` as a pre-release, with a tag such as `v1.0.1-test1`. They are only listed on the releases page and never replace the newest release.

For a release, merge `dev` into `main` and publish a release on GitHub with a new tag such as `v1.0.1` on `main`. A workflow then packs `stockmyfood.tar.gz` with `package.sh` and adds it, which takes about a minute. The installation guide always points to the newest release.

## Develop

```sh
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
export STOCKMYFOOD_DEBUG=1
python manage.py migrate
python manage.py setup_link
python manage.py runserver
```

Before a commit:

```sh
ruff check . && ruff format --check .
python manage.py test
```

After changing texts (needs gettext), run this, translate the new entries in `locale/de/LC_MESSAGES` and `locale/fr/LC_MESSAGES`, and finish with `python manage.py compilemessages`:

```sh
python manage.py makemessages -l de -l fr
python manage.py makemessages -l de -l fr -d djangojs -i "*/vendor/*" -i staticfiles
```
