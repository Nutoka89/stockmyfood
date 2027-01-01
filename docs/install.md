<p align="right"><a href="../README.md">Start page</a> · <b>English</b> · <a href="install.de.md">Deutsch</a></p>

# Installing StockMyFood

You need Docker with Compose, and curl.

```sh
curl -fL https://github.com/nutoka89/stockmyfood/releases/latest/download/stockmyfood.tar.gz | tar xz
cd stockmyfood
docker compose up -d --build
```

Then open `http://ADDRESS-OF-THIS-MACHINE:8000` in the browser and create the household. Whoever does this first becomes its owner, so do it right away. Everyone else joins with an invitation link from the app.

**http or https?** At home, http works. But phones only allow the live camera on `https://` addresses, so with http you photograph each barcode instead. [Stock and shopping list without reception](guide.md#as-an-app-on-your-phone) need https, too. Passwords also travel unencrypted through your network. For https, put a reverse proxy with a certificate in front, copy `.env.example` to `.env` and enter the address in `STOCKMYFOOD_URL`.

**On the internet?** Set `STOCKMYFOOD_SETUP=link` before the first start. Then the household can only be created with the link that `docker compose logs stockmyfood` shows. Never offer the app on the internet without https.

| Setting | Meaning |
| --- | --- |
| `STOCKMYFOOD_URL` | Address in the browser, several separated by commas. If all of them use https, the app only answers there and cookies are only sent over https. Otherwise plain addresses from your home network, like `http://192.0.2.10:8000`, always work too. |
| `STOCKMYFOOD_SETUP` | `browser` (default in `compose.yaml`) or `link` |
| `STOCKMYFOOD_PORT` | Port on this machine, normally 8000 |
| `STOCKMYFOOD_TRUSTED_PROXIES` | Address or network of your reverse proxy. Only from there the app believes the visitor address in `X-Forwarded-For`. |
| `STOCKMYFOOD_MAIL_HOST`, `_PORT`, `_USER`, `_PASSWORD`, `_FROM` | Mail server, for example of your email provider. With it, the login page offers a link for a new password by email, and everyone can get a [weekly reminder](guide.md#reminder-by-email) of food that runs out. Port 465 is the default, any other port uses STARTTLS. The link starts with the first address in `STOCKMYFOOD_URL`, so set that too. |
| `STOCKMYFOOD_LOGIN_CODE` | `1` asks for a code by email when somebody logs in on a new device. Known devices stay as they are. Needs the mail server above. If no email arrives, a link from `docker compose exec stockmyfood python manage.py reset_link EMAIL` helps, the device you open it on is known afterwards. |
| `STOCKMYFOOD_SOURCE_URL` | Link to the source code. If you change the app and let others use it, the license asks you to point this to your version. |
| `TZ` | Time zone |

Locked out? This shows a link to choose a new password:

```sh
docker compose exec stockmyfood python manage.py reset_link you@example.com
```

## With or without a login

During setup and later under "More", "Management and settings", "Household and people", "Login", an owner decides whether using the stock needs a login. Without one, everyone in the home network can see and change the stock, share products and use the AI up to its daily limit. Settings, keys, people, imports and backups still need the account of an owner. Switching keeps all accounts and the stock. Without a login the app shows no people and no invitations, and the account of the owner is under "Login".

Only use this at home. It is not available with `STOCKMYFOOD_SETUP=link` or `STOCKMYFOOD_ASSISTANT=server`, even if it was on before. Visitors with a public address have to log in anyway. For that to work behind a reverse proxy, set `STOCKMYFOOD_TRUSTED_PROXIES`.

## Update

Go to the folder that contains `stockmyfood` and run the same commands as for the installation:

```sh
curl -fL https://github.com/nutoka89/stockmyfood/releases/latest/download/stockmyfood.tar.gz | tar xz
cd stockmyfood
docker compose up -d --build
```

Accounts, stock and your `.env` are kept. The app saves a backup before it changes the database. The version in use is at the bottom of "More", "Management and settings", and what is new is on the [release page](https://github.com/nutoka89/stockmyfood/releases).

If you installed it with `git clone`, use `git pull` instead of the first line, inside the folder.
