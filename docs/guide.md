<p align="right"><a href="../README.md">Start page</a> · <b>English</b> · <a href="guide.de.md">Deutsch</a></p>

# Using StockMyFood

Installation and settings of the server are in [install.md](install.md).

## The list

Choose the storage place at the top, or “Everything” for one list of all places. It names the place of each entry and searches them all. The app always opens with “Everything”. “Use first” shows only what should go soon, the most urgent on top. The search knows other words for the same thing (“shrimp” also finds prawns) and names matches in other storage places.

- Tap an entry to see and change all its details.
- Tap the amount or swipe the entry a little to the left, and the button for taking out appears. A long swipe takes out at once. “Undo” puts it back.
- "More" has "Recently taken out", where you can put something back later too. "Move" scans a product, label or compartment and asks for the new place.
- The button next to the search opens the view: filter by compartment or tag, sort, group (by category, compartment, age or best-before date) and choose which details to show. “Everything” is grouped by storage place instead of compartment. Every storage place and “Everything” remember their own view, on this device only. At first, every list is grouped by category.

## Storing

1. Scan the barcode. Above the camera picture you see where it will go, "Change" switches the storage place. Below that you can tap a compartment beforehand. It applies to everything you scan after that, until you tap "Done" or choose another one. The button at the bottom left of the camera picture turns the frame upright, handy for bottles and narrow packages. If your household knows the product already, your own details apply. Otherwise the app asks Open Food Facts.
2. If Open Food Facts does not know the barcode, the photo view for the AI opens right away. Take a photo of the front, then of the best-before date, and the AI fills in the rest. Nothing is sent before both photos are taken or you tap "No photo of the date". "Type it in" works without the AI. If none is set up or the daily limit is reached, you type in the name once.
3. Check briefly: name, amount, best-before date and place. The compartments are right below, one tap is enough, and if you choose none, you simply save without. Tap the name to change it. For a date, the digits are enough and the app adds the slashes: 122427 becomes 12/24/2027. If the package only shows the month, type 1227, then its last day counts. The button next to it opens the calendar. Everything else, such as brand, category, date of storing, minimum and note, is under "More details". If there is no picture, tap the camera symbol.
4. "Save and scan on" opens the camera again. "Done" ends the round. If sharing is turned on, the app then asks once whether you want to add new products to Open Food Facts.

After a scan the AI adds brand, category and tags, which can be turned off under "AI account". If a barcode cannot be read, the app points to the photo with the AI after ten seconds. Without https there is no live picture, and you take the same photos with the camera app.

If the [best-before date](#packaging-to-begin-with) is missing, the app wants an answer when you save, and that may be "Without". Favorites, the number below the barcode, homemade and loose food are under "Without barcode" when scanning. If you like, put a label on it that you printed beforehand and scan it as well. The app never gives out a number by itself.

## AI

Optional. An owner opens "More", "Management and settings", "AI and services", "AI account" and chooses one. It is used by everyone in the household:

- **Claude** with a key from the [Claude Console](https://platform.claude.com)
- **ChatGPT** with a key from the [OpenAI platform](https://platform.openai.com)
- **A model of your own** on a computer at home, see below

It then

- recognises products in photos and suggests name, brand, category and tags,
- reads the best-before date from the photo of the product or from one of its own. If the date is on the back or on the lid, you take a second photo right away, and both together are one request. You compare the date with the package, then save it. If the AI finds none, the app says so and offers another photo, which counts as another request. If there is still no date when you save, it asks again,
- adds missing details after a scan (can be switched off) or for the whole stock,
- suggests recipes from what should be used first,
- draws symbols for storage places.

You pay Anthropic or OpenAI for the use. The pages show estimates, and there is a daily limit, 30 requests at first. Without an AI, at the limit or without internet everything else keeps working. Once the requests for today are used up, the overview says what works again tomorrow.

Sent are the photos you take for it with the barcode you scanned, and the names, details and pictures of products, for recipes the stock list. Own photos are otherwise only sent when you start "Add missing details". Keys are stored in `assistant.json` in the data directory, readable only for the app, and are never shown again. Before the AI works through the stock, the app saves a backup, at most once a day.

You can also set the key on the server instead of in the app. With `STOCKMYFOOD_ASSISTANT=server`, the Claude key comes from `STOCKMYFOOD_CLAUDE_KEY` and the daily limit from `STOCKMYFOOD_CLAUDE_LIMIT`. As always, both apply to the whole household, which means everyone who uses this installation. The app then hides its settings for them, and it cannot be used without a login. Pass all three to the container yourself, `compose.yaml` does not.

### A model of your own

Enter the address of the computer it runs on, for example `http://192.168.1.10:11434`, and pick a model. There is no daily limit, and nothing leaves your network.

- **Ollama** needs `OLLAMA_HOST=0.0.0.0` to answer other computers. It has no password, so do not make it reachable from outside.
- **LM Studio, llama.cpp, vLLM** and others work through the OpenAI protocol (`/v1/chat/completions`). Give the model room for at least 8192 tokens there. With Ollama the app does that itself.
- Which model fits which computer: [suggestions](local-models.md).
- For photos the model has to see pictures. Small models make more mistakes. With Gemma 3 (4B) on four processor cores and without a graphics card, a photo took about a minute.
- Answers may take up to ten minutes. The app does not hold a request open that long, so a reverse proxy needs no special setting.

## Tutorial

New people find a tutorial on their list for two weeks, later under "More", "Management and settings". It runs the real pages with made-up stock in the browser: store something, look at it, take it out and filter the list. Nothing of it is saved.

## Shopping list

Under "More", "Shopping list" you write down what you need and tick it off in the shop. Everyone in the household has the same list and sees changes within seconds. The pencil changes or deletes an entry. Ticked entries stay for a day, in case you tapped the wrong one, and you can also delete them right away, one by one or all at once. If the connection breaks in the shop, you can go on ticking things off. The app passes it on once it has reception again.

Products with a barcode can have a minimum, set under "More details" when storing or editing. The app counts all storage places together and puts what has fallen below it on the list by itself. Once enough is bought and stored, it disappears again.

## Reminder by email

The app can remind you by email of food that should be used up. Choose how often under "More", "Management and settings", your name, "Reminder by email":

- **Every day:** The app looks every morning and only writes if something new is due. It names each product once, seven days before its date. Food without a date in a freezer counts once it has been there longer than set under "Point out after". The first email also names everything that is already due.
- **Once a week:** On the day you choose you get a list of everything to use up soon, including what was on the last one. How many days before the date that starts is set for every storage place under "Point out after", it is at least seven, and 30 in a freezer.

It is off at first. Everyone can switch it on for themselves, and owners choose on the same page who else gets it. Those who have switched it off themselves only get it again once they switch it on themselves. It arrives in the morning between 6 and 10. If nothing is due, nothing is sent.

The reminder only exists when the server has been given a [mail server](install.md). The link at the end of every email switches it off without a login.

## Stocktaking, favorites, review and table

- An entry can be remembered as a favorite. Favorites are offered while storing, for things that are bought or cooked again and again.
- "First stocktaking" is for what is already in the freezer. While it is on, storing asks for the rough age on all phones. The setup offers it at the end, later it is under "More", "Management and settings", "Storage places and labels". For a single thing, tap "Only roughly known" when storing. Estimates are always shown as such.
- "More", "Recently taken out", "Year in review" shows what was used most, what often ends up in the bin and what stayed longest, for everything or for one storage place. "Stock as a table" under "More", "Management and settings" downloads a CSV file, for owners it is in "Data and backups".

## Packaging to begin with

New products start with the packaging you used last. If you nearly always store bags, set "Packaging when storing" under "More", "Management and settings", "This device" to "Bag". It counts for this device, with and without a login. Products the app already knows keep their own packaging. For new ones the AI fills in what it recognises, unless you have chosen a fixed packaging here.

If the best-before date is missing when you save, the field turns orange: enter it, let the AI read it from a photo, or store without a date. At first it does not ask about frozen food, and never about homemade food with a label, where the day of storing counts. Change or switch this off for this device under "Ask for a missing best-before date".

## Eaten or thrown away

What you take out counts as eaten. For the bin there is a button with a bin right next to "Take 1". For parts of an amount it says "Throw away". If you tapped the wrong one, change it under "More", "Recently taken out". The year in review then shows what often ends up in the bin.

## As an app on your phone

The app can have its own symbol on the home screen and then runs in full screen, without any store. How to do it on iPhone and Android is explained under "More", "Management and settings", "This device", "As an app on your phone".

Without reception you can still read the stock and the shopping list as they were last time, and tick things off on the shopping list. For this the app has to run over [https](install.md), browsers do not allow it over http. The copy of the two lists is on the phone and is deleted when you log out. Product pictures are not part of it.

## Labels

Under "More", "Management and settings", "Storage places and labels", "Print labels" the app makes PDF sheets with QR codes: numbers (`GT-0001`) for food without a barcode, and codes for compartments (`FACH-0001`). Numbers are reserved when a sheet is made and never given out twice, so sheets can be printed ahead.

## Light and dark

The app is light or dark like your device. Under "More", "Management and settings", "This device", "Colors" everyone can choose one of them. The choice counts for this device only.

## Languages and country

The app speaks English, German and French. It follows the language of the device, and everyone can choose another one for their account. The country where the household shops is a separate setting under "More", "Management and settings", "Household and people", "Household". It decides in which language Open Food Facts names the products, so a German-speaking household in France gets the names from French packages.

## Adding to Open Food Facts

When Open Food Facts does not know a product, the household can add it there. This is off until an owner turns it on under "More", "Management and settings", "AI and services", "Open Food Facts account", with a free account there that the whole household uses. The list then offers new products after storing. Someone looks at each one and sends it, nothing is sent by itself. If Open Food Facts does not answer, the app keeps trying for a week.

- Sent are the barcode, name, brand, contents and language on the package, and the photo if its box is ticked. Place, time and camera are removed from the photo first. A random-looking number per person goes along, so that moderators can block one person instead of everyone. Contributions are public under the licenses of Open Food Facts.
- The user name and password are in `openfoodfacts.json` in the data directory, readable only for the app, and not in backups.
- `STOCKMYFOOD_FOOD_FACTS_TEST=1` uses the test server of Open Food Facts for looking up and adding. It has accounts of its own.

You can set this account on the server as well, with `STOCKMYFOOD_FOOD_FACTS_USER` and `STOCKMYFOOD_FOOD_FACTS_PASSWORD`. It applies to everyone in the household, and the app then only shows a switch to turn sharing on and off. Pass these to the container yourself, `compose.yaml` does not.

## Home Assistant

The [integration for Home Assistant](https://github.com/nutoka89/stockmyfood-homeassistant) shows your storage places with what is in them, the shopping list and a calendar with the best-before dates. If you like, it keeps the shopping list the same as a list you already use in Home Assistant. It needs Home Assistant 2026.11 or newer.

1. In Home Assistant, open "Settings", "Marketplace", add `https://github.com/nutoka89/stockmyfood-homeassistant` by link, install the integration and restart Home Assistant.
2. In StockMyFood, create an access as an owner under "More", "Management and settings", "AI and services", "Home Assistant".
3. In Home Assistant, open "Settings", "Devices & services", "Add integration", choose StockMyFood and enter the address and the key.

The key can read the stock and change the shopping list, nothing else. It works until you delete the access, or until the owner who made it is no longer an owner. With http, the key travels through your network unencrypted.

## Backups

The app saves a backup every night, and before an update, an import, restoring, emptying the stock and changes by the AI. It keeps the last 7 nightly ones and 10 others. Owners find them under "More", "Management and settings", "Data and backups", "Backups", where they can also make, download, restore and delete one.

- A backup is a ZIP file with the stock, its history and the pictures. Accounts, passwords, AI keys and `secret_key` are not in it.
- Restoring replaces the stock and leaves accounts alone. Printed codes stay valid, and numbers of labels are never given out again.
- The files are in `backups` in the data directory, so on the same disk as the app. To have them elsewhere, mount a folder of your choice there. It has to belong to user 1000:

  ```yaml
      volumes:
        - data:/data
        - /path/to/backups:/data/backups
  ```

- From the command line: `docker compose exec stockmyfood python manage.py backup`
- On a new server, set up the household, then choose the downloaded file under "More", "Management and settings", "Data and backups", "Import data from another server". Invite the others again.

## Log

"More", "Management and settings", "Data and backups", "Log" shows owners who opened or changed something, when, and with which device. You can filter by kind and person, search, and tap an entry for details such as the device. Without a login there are no names, so the log lists devices instead. If you switch the login on or off later, older entries stay and follow the new view.

- "Settings" on that page decides what is recorded (nothing, only changes, visits and changes, or every request) and for how long, 30 days to begin with. The app keeps at most 20,000 entries.
- Passwords, keys, photos and the text of notes are never in the log. No backup contains it, and restoring one leaves it alone.
- Behind a reverse proxy, the log only shows the addresses of the devices if `STOCKMYFOOD_TRUSTED_PROXIES` is set, see [installation](install.md).

## Import data from another server

In StockMyFood, an owner opens "More", "Management and settings", "Data and backups", "Import data from another server" and chooses a backup. This works with backups of another StockMyFood and of FoodStock, the predecessor of this app. Compartment and label codes stay valid. You can repeat this to start over with a newer backup, which replaces the whole stock.
