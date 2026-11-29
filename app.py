import sqlite3
import pandas as pd
import requests
import matplotlib.pyplot as plt
import streamlit as st
from bs4 import BeautifulSoup as bs

# ------------------------------------------------------------------
# A REMPLACER : les liens de tes deux formulaires d'évaluation
# ------------------------------------------------------------------
LIEN_KOBO = "https://ee.kobotoolbox.org/x/OXXSg9cy"
LIEN_GOOGLE_FORMS = "https://forms.gle/GUsGgtiJjKoHiTaM6"

DB = "donnees_collectees.db"
HEADERS = {"User-Agent": "Mozilla/5.0"}
ORDRE_MOIS = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet",
              "aout", "septembre", "octobre", "novembre", "decembre"]

st.set_page_config(page_title="Data Collection App", layout="wide")


# ------------------------------------------------------------------
# Fonctions
# ------------------------------------------------------------------
@st.cache_data
def charger(table):
    """Lire une table de la base SQLite."""
    conn = sqlite3.connect(DB)
    df = pd.read_sql_query(f"SELECT * FROM {table}", conn)
    conn.close()
    return df


def texte(element):
    """Texte d'une balise, ou None si elle n'existe pas."""
    return element.text.strip() if element else None


def scraper(source, nb_pages):
    """Scraper les premières pages d'une source (requests + BeautifulSoup)."""
    data = []
    for index_page in range(1, nb_pages + 1):

        if source == "Books to Scrape":
            url = f"https://books.toscrape.com/catalogue/page-{index_page}.html"
        elif source == "Gaaraas (annonces auto)":
            url = f"https://www.gaaraas.com/fr/users/dakar-auto?page={index_page}"
        else:
            url = f"https://dakar-auto.com/senegal/motos-and-scooters-3?&page={index_page}"

        # get the url
        reponse = requests.get(url, headers=HEADERS, timeout=30)
        reponse.encoding = "utf-8"
        # récupérer le contenu de la page
        soup_page = bs(reponse.text, "html.parser")

        if source == "Books to Scrape":
            containers = soup_page.find_all("article", "product_pod")
            for container in containers:
                try:
                    data.append({
                        "titre": container.find("h3").find("a")["title"],
                        "prix": container.find("p", "price_color").text,
                        "disponibilite": container.find("p", "availability").text.strip(),
                        "note": container.find("p", "star-rating")["class"][-1],
                    })
                except Exception:
                    pass

        elif source == "Gaaraas (annonces auto)":
            containers = soup_page.find_all("div", "ad-specification")
            for container in containers:
                try:
                    km = container.find("div", "ad-vehicle-mileage")
                    boite = container.find("div", "transmission")
                    data.append({
                        "titre": container.find("h4")["title"],
                        "prix": texte(container.find("span", "price")),
                        "kilometrage": texte(km.find("div", "value")) if km else None,
                        "boite": texte(boite.find("span")) if boite else None,
                        "region": texte(container.find("div", "location")),
                    })
                except Exception:
                    pass

        else:
            containers = soup_page.find_all("div", "listing-card")
            for container in containers:
                try:
                    li = container.find_all("li", "listing-card__attribute")
                    data.append({
                        "titre": container.find("h2").find("a")["title"],
                        "prix": texte(container.find("h3", "listing-card__header__price")),
                        "kilometrage": li[1].text.strip() if len(li) > 1 else None,
                        "categorie": texte(container.find("h4", "listing-card__header__category")),
                        "etat": texte(container.find("small")),
                        "region": texte(container.find("span", "province")),
                    })
                except Exception:
                    pass

    return pd.DataFrame(data)


def graphique(serie, titre, genre="bar"):
    """Dessiner un graphique à partir d'une série pandas."""
    fig, ax = plt.subplots(figsize=(6, 3.5))
    serie.plot(kind=genre, ax=ax)
    ax.set_title(titre)
    ax.set_xlabel("")
    ax.set_ylabel("")
    plt.tight_layout()
    st.pyplot(fig)
    plt.close(fig)


# ------------------------------------------------------------------
# En-tête
# ------------------------------------------------------------------
st.title("DATA COLLECTION APP")
st.markdown(
    """
Cette application permet de **scraper**, **télécharger** et **visualiser** des données collectées sur quatre sources.

* **Bibliothèques Python :** pandas, sqlite3, requests, BeautifulSoup, matplotlib, streamlit
* **Sources :** [Books to Scrape](https://books.toscrape.com), [Gaaraas](https://www.gaaraas.com),
  [Dakar-Auto](https://dakar-auto.com) et les bulletins climatologiques mensuels de l'ANACIM (2020 et 2021)
"""
)

# ------------------------------------------------------------------
# Les 3 boutons
# ------------------------------------------------------------------
if "page" not in st.session_state:
    st.session_state.page = "accueil"

col1, col2, col3 = st.columns(3)
if col1.button("1. Scraper des données", use_container_width=True):
    st.session_state.page = "scraper"
if col2.button("2. Télécharger les données brutes", use_container_width=True):
    st.session_state.page = "telecharger"
if col3.button("3. Dashboard (données nettoyées)", use_container_width=True):
    st.session_state.page = "dashboard"

st.divider()

# ------------------------------------------------------------------
# Option 1 : scraper sur plusieurs pages
# ------------------------------------------------------------------
if st.session_state.page == "accueil":
    st.info("Choisis une option avec l'un des trois boutons ci-dessus.")

elif st.session_state.page == "scraper":
    st.header("Scraper des données sur plusieurs pages")
    source = st.selectbox("Source", ["Books to Scrape", "Gaaraas (annonces auto)",
                                     "Dakar-Auto (motos et scooters)"])
    nb_pages = st.slider("Nombre de pages à scraper", 1, 10, 2)

    if st.button("Lancer le scraping"):
        with st.spinner("Scraping en cours..."):
            try:
                df_scrape = scraper(source, nb_pages)
                st.success(f"{df_scrape.shape[0]} lignes collectées sur {nb_pages} page(s).")
                st.dataframe(df_scrape)
                st.download_button("Télécharger ces données (CSV)",
                                   df_scrape.to_csv(index=False).encode("utf-8"),
                                   file_name="scraping.csv", mime="text/csv")
            except Exception as erreur:
                st.error(f"Le scraping a échoué : {erreur}")

# ------------------------------------------------------------------
# Option 2 : télécharger les données NON nettoyées
# ------------------------------------------------------------------
elif st.session_state.page == "telecharger":
    st.header("Télécharger les données brutes (non nettoyées)")
    st.caption("Books, Gaaraas et Dakar-Auto : export de l'extension Web Scraper. "
               "Bulletins : tableau extrait des PDF avant nettoyage.")

    tables_brutes = {
        "Books to Scrape": "books_brut",
        "Gaaraas": "gaaraas_brut",
        "Dakar-Auto (motos et scooters)": "motos_brut",
        "Bulletins météo (2020 et 2021)": "bulletins_brut",
    }
    for nom, table in tables_brutes.items():
        df_brut = charger(table)
        st.subheader(nom)
        st.write(f"{df_brut.shape[0]} lignes, {df_brut.shape[1]} colonnes")
        st.dataframe(df_brut.head(5))
        st.download_button(f"Télécharger {nom}",
                           df_brut.to_csv(index=False).encode("utf-8"),
                           file_name=f"{table}.csv", mime="text/csv", key=table)

# ------------------------------------------------------------------
# Option 3 : Dashboard des données NETTOYÉES
# ------------------------------------------------------------------
elif st.session_state.page == "dashboard":
    st.header("Dashboard (données nettoyées)")
    source = st.selectbox("Source", ["Books to Scrape", "Gaaraas", "Dakar-Auto (motos et scooters)",
                                     "Bulletins météo"])

    if source == "Books to Scrape":
        df = charger("books_nettoye")
        m1, m2, m3 = st.columns(3)
        m1.metric("Livres", df.shape[0])
        m2.metric("Prix moyen (£)", round(df["prix"].mean(), 2))
        m3.metric("Note moyenne", round(df["note"].mean(), 2))

        c1, c2 = st.columns(2)
        with c1:
            graphique(df["note"].value_counts().sort_index(), "Nombre de livres par note")
        with c2:
            fig, ax = plt.subplots(figsize=(6, 3.5))
            ax.hist(df["prix"], bins=20)
            ax.set_title("Distribution des prix (£)")
            plt.tight_layout()
            st.pyplot(fig)
            plt.close(fig)
        graphique(df["categorie"].value_counts().head(10).sort_values(),
                  "10 catégories les plus fréquentes", "barh")

    elif source == "Gaaraas":
        df = charger("gaaraas_nettoye")
        m1, m2, m3 = st.columns(3)
        m1.metric("Annonces", df.shape[0])
        m2.metric("Prix médian (FCFA)", int(df["prix"].median()))
        m3.metric("Kilométrage médian", int(df["kilometrage"].median()))

        c1, c2 = st.columns(2)
        with c1:
            graphique(df["marque"].value_counts().head(10).sort_values(),
                      "10 marques les plus fréquentes", "barh")
        with c2:
            graphique(df.groupby("annee")["prix"].median(), "Prix médian selon l'année", "line")
        graphique(df["boite"].value_counts(), "Type de boîte de vitesses")

    elif source == "Dakar-Auto (motos et scooters)":
        df = charger("motos_nettoye")
        m1, m2, m3 = st.columns(3)
        m1.metric("Annonces", df.shape[0])
        m2.metric("Prix médian (FCFA)", int(df["prix"].median()))
        m3.metric("Kilométrage médian", int(df["kilometrage"].median()))

        c1, c2 = st.columns(2)
        with c1:
            graphique(df["etat"].value_counts(), "Neuf ou occasion")
        with c2:
            graphique(df["marque"].value_counts().head(10).sort_values(),
                      "10 marques les plus fréquentes", "barh")
        graphique(df.groupby("categorie")["prix"].median(), "Prix médian par catégorie")

    else:
        df = charger("bulletins_nettoye")
        mois_ok = [m for m in ORDRE_MOIS if m in df["mois"].unique()]
        m1, m2, m3 = st.columns(3)
        m1.metric("Lignes", df.shape[0])
        m2.metric("Stations", df["station"].nunique())
        m3.metric("Bulletins", df.groupby(["annee", "mois"]).ngroups)

        c1, c2 = st.columns(2)
        with c1:
            graphique(df.groupby("mois")["tmax_maxmax"].mean().reindex(mois_ok),
                      "Température maximale moyenne par mois (°C)")
        with c2:
            graphique(df.groupby(["mois", "annee"])["tmax_maxmax"].mean().unstack().reindex(mois_ok),
                      "2020 et 2021 : température maximale moyenne (°C)")
        graphique(df.groupby("station")["tmax_maxmax"].mean().sort_values().tail(10),
                  "10 stations les plus chaudes (°C)", "barh")

    with st.expander("Voir le tableau de données"):
        st.dataframe(df)

# ------------------------------------------------------------------
# Formulaires d'évaluation
# ------------------------------------------------------------------
st.divider()
st.subheader("Évaluer l'application")
f1, f2 = st.columns(2)
f1.link_button("Formulaire Kobo", LIEN_KOBO, use_container_width=True)
f2.link_button("Formulaire Google Forms", LIEN_GOOGLE_FORMS, use_container_width=True)
