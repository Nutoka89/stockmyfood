<p align="right"><a href="../README.md">Start page</a> · <b>English</b> · <a href="faq.de.md">Deutsch</a></p>

# Frequently asked questions

The [guide](guide.md) and the [installation](install.md) explain everything in more detail.

## Best-before dates

### Why does the app not ask for the best-before date of frozen food?

In the freezer it mostly matters how long something has been frozen, and home cooking has no printed date anyway. So the app remembers the day it was frozen and points out what has been there for too long. After how many months is up to you, set it for the storage place under "Point out after".

If you would like to be asked anyway, set "Ask for a missing best-before date" under "More", "Management and settings", "This device" to "Yes, always". It counts for this device. You can enter a date at any time, even without being asked.

### Why does it ask in the fridge and the pantry?

There the date tells you what to use first. If it is missing when you save, you can enter it, let the AI read it from a photo, or store without a date. If the question bothers you, switch it off for your device under "Ask for a missing best-before date". The app never asks about homemade food with a label.

### Why does the AI find no date in my photo?

It is often on the back or on the lid, or only faintly printed. If a digit cannot be read for certain, the AI is told to give no date rather than a wrong one. That is why you take a photo of the date right after the front, and both photos together are one request. Go very close to the date, or type it in. Always compare a date that was read with the package before you save.

### Is the date not in the barcode?

No. The usual barcode only says which product it is. Every package has its own date, so the app needs it each time.

## On the phone

### How do I get the app on my phone without a store?

StockMyFood runs in the browser. "More", "Management and settings", "This device", "As an app on your phone" explains how to add it to the home screen on iPhone and Android. It then has its own symbol and opens in full screen. New versions come with the update of the server, there is nothing to do on the phone.

### Why does the live camera not work?

Phones only allow it on `https://` addresses. If your app runs over http, take a photo of the barcode instead. That works just as well, it only takes a little longer. How to set up https is explained in the [installation](install.md). If the app already runs over https, the browser usually lacks permission to use the camera, see its settings.

### What works without reception?

You can read the stock and the shopping list as they were last time, and tick things off on the shopping list. The app passes that on once it has reception again. Everything else needs a connection to your server. Reading without reception also needs https.

### Can I use the app away from home?

Yes, if your server can be reached from there, for example through a VPN into your home network. If you want to offer it directly on the internet, only do so with https and with `STOCKMYFOOD_SETUP=link`, see [installation](install.md).

## AI

### Do I need an AI?

No. Scanning, storing, taking out, searching and the shopping list work without one. The AI helps with products whose barcode is unknown, reads the best-before date from a photo, fills in brand and category, and suggests recipes.

### What does the AI cost?

With a key of your own you pay the provider directly for what you use. With the model that is set at first, a photo costs well under one US cent by the app's estimate (as of January 2027). The estimate for each model is shown next to it. A daily limit, 30 requests at first, guards against surprises. With a [model on your own computer](local-models.md) there are no fees.

### What happens when the requests for today are used up?

The app tells you on the overview and wherever you need the AI. The next day it goes on by itself. Until then you enter details by hand, and everything else works as usual. Once only a third is left, the AI stops adding details by itself, so that some remain for your photos.

### Which data does the AI get?

Photos you take for it with the barcode you scanned, and names, details and pictures of products, for recipes the stock list. The [guide](guide.md#ai) has the details. With a model of your own, none of this leaves your network. Without an AI, none of it is sent to one.

## Your data

### What happens to my stock and my photos?

They are yours. Nobody sells them or uses them for advertising, and the app has neither ads nor tracking. Stock and photos are kept on the server the app runs on. The picture of the live camera stays on your phone, and the barcode is read there too.

Other services only get what they need for their task:

- **Open Food Facts** gets the barcode when your household does not know a product yet. Only what you send yourself is published there.
- **The AI** gets the photos you take for it, and the stock list for recipes. If details of a product are missing after a scan, it adds them by itself. For that it gets the name, details and picture from Open Food Facts, but none of your photos. You can switch this off. It only gets other photos of yours when you let it complete or check the whole stock.
- **Email and Home Assistant** only get something from your stock if someone switches them on.

## Storing and shopping

### What if a barcode is unknown?

Then you enter the name once, or let the AI recognise the product in a photo. Your household knows it at the next scan. If you like, you can also add the product to Open Food Facts, so that everyone benefits.

### How do I store home cooking?

Tap "Without barcode" and "Type it in" when scanning, enter a name and save. To tell your boxes apart, print labels with QR codes beforehand and stick them on. To take something out, just scan its label.

### I took something out by mistake. What now?

Tap "Undo" right away. If the message is gone, find it under "More", "Recently taken out" and put it back from there. That is also where you change whether it was eaten or thrown away.

### How does something get on the shopping list by itself?

Give the product a minimum under "More details" when storing or editing. When the stock falls below it, it is on the list. This works for products with a barcode. Everything else you write down yourself.

## Household and server

### Does everyone need an account?

Not necessarily. With accounts, each person has their own language and their own reminder, and the log shows names. At home you can also switch off the login, then anyone in your home network just opens the app. The settings stay protected by the account of the owner.

### Does it work with Home Assistant?

Yes, from Home Assistant 2026.11, with your own server and with our cloud. It shows your storage places with what is in them, the shopping list and a calendar with the best-before dates. The shopping list can also be kept the same as a list you already use there. [Here is how to set it up](guide.md#home-assistant)

### Why do I get no reminder by email?

The server needs a [mail server](install.md) for it, and the reminder has to be switched on under "More", "Management and settings", your name, "Reminder by email". If nothing is due, nothing is sent. The daily one names each product only once, seven days before its date.

### Will I lose my data when I update?

No. Accounts, stock and settings stay, and before the app changes the database, it saves a backup. To update, run [the same three commands](install.md#update) as for the installation.

### How do I back up my stock?

The app does it by itself every night. But the files are on the same disk as the app. So download one now and then, or keep the folder somewhere else as described in the [guide](guide.md#backups).

### How do I move to another server?

Download a backup, set up StockMyFood on the new server and choose "Import data from another server" there. Stock, history and pictures move, and printed labels stay valid. Accounts and keys are not in the backup, so invite the others again.

### I forgot my password. What now?

With a mail server set up, the login page sends you a link by email. Without one, create a link on the server, [the command is in the installation](install.md).
