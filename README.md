# Where's My Bus (Depot)

Run locally with Python 3.11 or 3.12:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Allow location access in your browser. The lookup form only appears inside a
configured NYCSBUS depot. If location access was denied, enable it for the site
and reload.

To look up a bus, set `geotab_username`, `geotab_password`, and `mapbox_token`
in `.streamlit/secrets.toml` (local) or the app's Secrets settings (Streamlit
Community Cloud). Use the same names in either environment:

```toml
geotab_username = "your Geotab username"
geotab_password = "your Geotab password"
mapbox_token = "your Mapbox public access token"
```

Run the regression tests with `python -m unittest discover -s tests -v`. They
do not require credentials or contact Geotab.