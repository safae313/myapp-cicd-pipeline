# Mini Boutique Flask

Petite boutique locale en Flask et SQLite : catalogue, panier, checkout et confirmation simulée.

## Prérequis

- Python 3.9 ou plus récent
- pip

## Lancer sous Windows

```powershell
cd flask_local_shop
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

## Lancer sous Linux/macOS

```bash
cd flask_local_shop
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Ouvrir ensuite http://127.0.0.1:5000 dans le navigateur.

La base `shop.db` est initialisée au lancement. Les logs se trouvent dans `logs/app.log`.
