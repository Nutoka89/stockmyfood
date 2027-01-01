<p align="right"><b>English</b> · <a href="README.de.md">Deutsch</a></p>

<p align="center"><img src="docs/images/hero.webp" alt="StockMyFood. Always know what is in your freezer, fridge and pantry." width="100%"></p>

<p align="center"><b>Scan it in, scan it out, and stop finding soup from three winters ago.</b><br>
Runs at home on your own server, on every phone in the household, without an app store.</p>

<p align="center"><a href="https://demo.stockmy.food"><img src="docs/images/try-demo.svg" alt="Try the live demo" width="300"></a>&nbsp;
<a href="https://stockmyfood.com"><img src="docs/images/website.svg" alt="Website" width="220"></a><br>
<sub>Right in the browser, with made-up stock. Nothing to install.</sub></p>

<p align="center">No server of your own? In our cloud you get <a href="https://stockmyfood.com">your own instance for free</a>.</p>

<p align="center"><a href="#quick-start">Quick start</a> · <a href="#features">Features</a> · <a href="docs/guide.md">Guide</a> · <a href="docs/faq.md">FAQ</a> · <a href="docs/install.md">Installation</a> · <a href="docs/develop.md">Development</a></p>

## See it in action

<p align="center"><img src="docs/images/demo.webp" alt="Animation: scan a bag of peas, choose the amount and drawer, save, find it in the list and take it out" width="300"></p>

<p align="center">Open "Store", hold the package in front of the camera, save. Taking out works the same way.</p>

## Features

<table>
<tr>
<td width="33%" valign="top" align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/fridge-dark.webp"><img src="docs/images/fridge-light.webp" alt="List of the fridge with days left" width="100%"></picture>

**What has to go**<br>See what runs out soon and should be used first.

</td>
<td width="33%" valign="top" align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/editor-dark.webp"><img src="docs/images/editor-light.webp" alt="Form for storing with name, picture and amount filled in" width="100%"></picture>

**Stored in seconds**<br>Name and picture come with the barcode.

</td>
<td width="33%" valign="top" align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/shopping-dark.webp"><img src="docs/images/shopping-light.webp" alt="Shopping list with own entries and everything that runs low" width="100%"></picture>

**Never run out**<br>What runs low lands on the shopping list.

</td>
</tr>
<tr>
<td width="33%" valign="top" align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/recipe-dark.webp"><img src="docs/images/recipe-light.webp" alt="Recipe idea made from the stock" width="100%"></picture>

**Recipe ideas**<br>From what is there, if you use an AI.

</td>
<td width="33%" valign="top" align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/review-dark.webp"><img src="docs/images/review-light.webp" alt="Year in review with what was used and what was thrown away" width="100%"></picture>

**Year in review**<br>What you use and what stays too long.

</td>
<td width="33%" valign="top" align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/admin-dark.webp"><img src="docs/images/admin-light.webp" alt="Administration with AI account, login, backups and log" width="100%"></picture>

**Yours to run**<br>Accounts, backups and log in one place.

</td>
</tr>
</table>

**Storing and finding**
- 📷 Barcode scanner in the browser. The phone reads the code itself, and the live picture is neither sent nor saved.
- 🗂️ One list per storage place, grouped by category, with filters, sorting and a search that finds "courgette" when it says "zucchini".
- 👆 Take out with a swipe, move things by scanning, and put back what you took out by mistake.
- 🌍 Names and pictures from [Open Food Facts](https://world.openfoodfacts.org). Products missing there can be added from the app if you like.
- ⏳ If the best-before date is missing when you store something, the app asks. Frozen food counts from the day it was frozen, without a question.
- 🧊 Freezers, fridges, shelves and cellars, with compartments that have codes of their own.
- 🍲 Labels with QR codes for homemade food, printed ahead on sheets.
- 📦 The packaging is already chosen: the last one you used or a fixed one, different on every device.
- 🗑️ Eaten or thrown away? One tap when taking out, and the year in review shows what often ends up in the bin.
- ⭐ Favorites for what you buy or cook again and again.

**Together**
- 👨‍👩‍👧 Everyone joins with an invitation link. Or do without logins at home.
- 🛒 One shopping list for everyone: what runs low is on it by itself, the rest you write down and tick off in the shop.
- 📱 An app on your home screen if you like, without a store. Stock and shopping list can be read without reception.
- 🏡 Storage places, shopping list and a best-before calendar in [Home Assistant](docs/guide.md#home-assistant), too.
- ⏰ A short email once a week with everything to use up soon. Everyone switches it on for themselves.
- ✉️ Forgot your password? With your own mail server you get a link by email and, if you like, a code for every new device. [How to set it up](docs/install.md)
- 🗣️ English, German and French, for each person.
- 🎓 A tutorial with made-up stock for everyone who is new.

**Optional AI**
- ✨ Recognises products in photos, reads the best-before date, fills in brand and category, suggests recipes. If a barcode is unknown, the app asks by itself whether the AI should help.
- 🔑 With your own key for an [AI service](docs/guide.md#ai), or [a model on your own computer](docs/local-models.md).
- 🚦 A daily limit keeps the costs in check. Everything else works without an AI.

**Your data**
- 🏠 Your stock and your product photos are stored on your own server. New barcodes are looked up at Open Food Facts, and the AI you choose gets [only what it needs](docs/guide.md#ai), such as a photo you take for it.
- 💾 A backup every night, restored with a few taps. The stock is also there as a table.
- 🧾 A [log](docs/guide.md#log) shows owners who opened or changed what, and when. You decide how much it records and for how long.
- 🌙 Light and dark, like your phone or as you choose.

## Quick start

You need Docker with Compose, and curl.

```sh
curl -fL https://github.com/nutoka89/stockmyfood/releases/latest/download/stockmyfood.tar.gz | tar xz
cd stockmyfood
docker compose up -d --build
```

Then open `http://ADDRESS-OF-THIS-MACHINE:8000` and create the household right away, because whoever comes first becomes its owner. The setup leads through the first storage places and the AI.

> [!NOTE]
> With http everything works except the live camera, so you photograph each barcode instead. Phones only allow the live camera on `https://` addresses. [Setting up https and other options](docs/install.md)

## More

| | |
| --- | --- |
| [Installation](docs/install.md) | https, settings, running it on the internet, login, updates |
| [Guide](docs/guide.md) | AI, labels, shopping list, backups, log, import |
| [FAQ](docs/faq.md) | Best-before dates, phones, AI and its cost, updates, moving |
| [Models for an AI at home](docs/local-models.md) | Which one fits which computer |
| [Development](docs/develop.md) | How it is built, tests, translations |

The branch `main` is the released version. New things are tried out in the branch `dev` first, see [Development](docs/develop.md#branches).

## License

[AGPL-3.0-or-later](LICENSE). Product data comes from Open Food Facts under the ODbL, product pictures under CC BY-SA. The products, their packaging and the recipe in the pictures here are made up.
