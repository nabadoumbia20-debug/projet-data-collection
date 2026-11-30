import sqlite3
import pandas as pd
import requests
import altair as alt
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

NOMS_MOIS = {"fevrier": "Février", "decembre": "Décembre", "aout": "Août"}


def nom_mois(m):
    """Affichage d'un mois : 'fevrier' devient 'Février'."""
    return m if m == "Tous" else NOMS_MOIS.get(m, m.capitalize())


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


def filtre_multi(df, base, colonne, label, source, ordre=None):
    """Filtre à choix multiples (barre latérale) : tout est coché au départ."""
    existantes = set(base[colonne].unique())
    options = [o for o in ordre if o in existantes] if ordre else sorted(existantes)
    choix = st.sidebar.multiselect(label, options, default=options, key=f"{source}_{colonne}")
    return df[df[colonne].isin(choix)]


def filtre_plage(df, base, colonne, label, source, entier=True):
    """Filtre par plage de valeurs (barre latérale)."""
    mini, maxi = base[colonne].min(), base[colonne].max()
    if entier:
        mini, maxi = int(mini), int(maxi)
    else:
        mini, maxi = float(mini), float(maxi)
    if mini == maxi:
        return df
    debut, fin = st.sidebar.slider(label, mini, maxi, (mini, maxi), key=f"{source}_{colonne}")
    return df[df[colonne].between(debut, fin)]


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
# Les 4 boutons (alignés)
# ------------------------------------------------------------------
if "page" not in st.session_state:
    st.session_state.page = "accueil"

BOUTONS = [("scraper", "1. Scraper des données"),
           ("telecharger", "2. Télécharger les données brutes"),
           ("dashboard", "3. Dashboard (données nettoyées)"),
           ("evaluer", "4. Évaluer l'application")]

for colonne, (nom_page, libelle) in zip(st.columns(4), BOUTONS):
    actif = st.session_state.page == nom_page
    if colonne.button(libelle, use_container_width=True, key=f"btn_{nom_page}",
                      type="primary" if actif else "secondary"):
        st.session_state.page = nom_page
        st.rerun()

st.divider()

# ------------------------------------------------------------------
# Accueil
# ------------------------------------------------------------------
if st.session_state.page == "accueil":
    st.info("Choisis une option avec l'un des quatre boutons ci-dessus.")

# ------------------------------------------------------------------
# Option 1 : scraper sur plusieurs pages
# ------------------------------------------------------------------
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
# Option 3 : Dashboard des données NETTOYÉES (avec filtres)
# ------------------------------------------------------------------
elif st.session_state.page == "dashboard":
    st.header("Dashboard (données nettoyées)")
    source = st.selectbox("Source", ["Books to Scrape", "Gaaraas", "Dakar-Auto (motos et scooters)",
                                     "Bulletins météo"])
    if source != "Bulletins météo":
        st.sidebar.header("Filtres")
        st.sidebar.caption("Choisis ce que tu veux visualiser : les graphiques se mettent à jour.")

    # ---------------- Books ----------------
    if source == "Books to Scrape":
        base = charger("books_nettoye")
        df = filtre_multi(base, base, "categorie", "Catégorie", source)
        df = filtre_plage(df, base, "note", "Note", source)
        df = filtre_plage(df, base, "prix", "Prix (£)", source, entier=False)
        if df.empty:
            st.warning("Aucune donnée pour ces filtres.")
            st.stop()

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

    # ---------------- Gaaraas ----------------
    elif source == "Gaaraas":
        base = charger("gaaraas_nettoye")
        df = filtre_multi(base, base, "marque", "Marque", source)
        df = filtre_multi(df, base, "boite", "Boîte de vitesses", source)
        df = filtre_plage(df, base, "annee", "Année", source)
        df = filtre_plage(df, base, "prix", "Prix (FCFA)", source)
        if df.empty:
            st.warning("Aucune donnée pour ces filtres.")
            st.stop()

        m1, m2, m3 = st.columns(3)
        m1.metric("Annonces", df.shape[0])
        m2.metric("Prix médian (FCFA)", int(df["prix"].median()))
        m3.metric("Kilométrage médian", int(df["kilometrage"].median()))

        c1, c2 = st.columns(2)
        with c1:
            graphique(df["marque"].value_counts().head(10).sort_values(),
                      "Marques les plus fréquentes", "barh")
        with c2:
            graphique(df.groupby("annee")["prix"].median(), "Prix médian selon l'année", "line")
        graphique(df["boite"].value_counts(), "Type de boîte de vitesses")

    # ---------------- Motos ----------------
    elif source == "Dakar-Auto (motos et scooters)":
        base = charger("motos_nettoye")
        df = filtre_multi(base, base, "etat", "État", source)
        df = filtre_multi(df, base, "categorie", "Catégorie", source)
        df = filtre_multi(df, base, "marque", "Marque", source)
        df = filtre_plage(df, base, "annee", "Année", source)
        if df.empty:
            st.warning("Aucune donnée pour ces filtres.")
            st.stop()

        m1, m2, m3 = st.columns(3)
        m1.metric("Annonces", df.shape[0])
        m2.metric("Prix médian (FCFA)", int(df["prix"].median()))
        m3.metric("Kilométrage médian", int(df["kilometrage"].median()))

        c1, c2 = st.columns(2)
        with c1:
            graphique(df["etat"].value_counts(), "Neuf ou occasion")
        with c2:
            graphique(df["marque"].value_counts().head(10).sort_values(),
                      "Marques les plus fréquentes", "barh")
        graphique(df.groupby("categorie")["prix"].median(), "Prix médian par catégorie")

    # ---------------- Bulletins : année, mois, station (avec "Tous") ----------------
    else:
        base = charger("bulletins_nettoye")
        TEMPERATURES = {
            "tmax_maxmax": "Tmax la plus élevée",
            "tmax_minmax": "Tmax la plus basse",
            "tmin_maxmin": "Tmin la plus élevée",
            "tmin_minmin": "Tmin la plus basse",
        }
        mois_dispo = [m for m in ORDRE_MOIS if m in set(base["mois"])]

        # les 4 filtres, en haut de la page
        fa, fm, fs, fv = st.columns(4)
        annee_choisie = fa.selectbox("Année", ["Tous"] + sorted(base["annee"].unique().tolist()))
        mois_choisi = fm.selectbox("Mois", ["Tous"] + mois_dispo, format_func=nom_mois)
        station_choisie = fs.selectbox("Station", ["Tous"] + sorted(base["station"].unique().tolist()))
        variable = fv.selectbox("Température à visualiser", list(TEMPERATURES.keys()),
                                format_func=lambda c: TEMPERATURES[c])

        # application des filtres ("Tous" = pas de filtre)
        df = base.copy()
        if annee_choisie != "Tous":
            df = df[df["annee"] == annee_choisie]
        if mois_choisi != "Tous":
            df = df[df["mois"] == mois_choisi]
        if station_choisie != "Tous":
            df = df[df["station"] == station_choisie]

        if df.empty:
            st.warning("Aucun bulletin pour cette combinaison (par exemple, mars 2021 n'est pas disponible). "
                       "Change l'année ou le mois.")
            st.stop()

        mois_ok = [m for m in ORDRE_MOIS if m in df["mois"].unique()]
        mois_ok_aff = [nom_mois(m) for m in mois_ok]

        m1, m2, m3 = st.columns(3)
        m1.metric("Lignes", df.shape[0])
        m2.metric("Stations", df["station"].nunique())
        m3.metric("Bulletins", df.groupby(["annee", "mois"]).ngroups)

        # graphique 1 : les 4 températures de la sélection
        quatre = pd.DataFrame({"temperature": list(TEMPERATURES.values()),
                               "valeur": [round(df[c].mean(), 1) for c in TEMPERATURES]})
        g1 = alt.Chart(quatre).mark_bar().encode(
            x=alt.X("temperature:N", sort=None, title=""),
            y=alt.Y("valeur:Q", title="°C"),
            tooltip=["temperature", "valeur"],
        ).properties(title="Les 4 températures de la sélection (moyenne, °C)", height=300)

        # graphique 2 : par mois (une couleur par année)
        par_mois = df.groupby(["mois", "annee"])[variable].mean().round(1).reset_index()
        par_mois["mois"] = par_mois["mois"].map(nom_mois)
        par_mois["annee"] = par_mois["annee"].astype(str)
        g2 = alt.Chart(par_mois).mark_bar().encode(
            x=alt.X("mois:N", sort=mois_ok_aff, title=""),
            y=alt.Y(f"{variable}:Q", title="°C"),
            color=alt.Color("annee:N", title="Année"),
            xOffset="annee:N",
            tooltip=["mois", "annee", variable],
        ).properties(title=f"{TEMPERATURES[variable]} : par mois (°C)", height=300)

        # graphique 3 : par station
        par_station = df.groupby("station")[variable].mean().round(1).reset_index()
        g3 = alt.Chart(par_station).mark_bar().encode(
            y=alt.Y("station:N", sort="-x", title=""),
            x=alt.X(f"{variable}:Q", title="°C"),
            tooltip=["station", variable],
        ).properties(title=f"{TEMPERATURES[variable]} : par station (°C)", height=max(150, 28 * len(par_station)))

        c1, c2 = st.columns(2)
        with c1:
            st.altair_chart(g1, use_container_width=True)
        with c2:
            st.altair_chart(g2, use_container_width=True)
        st.altair_chart(g3, use_container_width=True)

    with st.expander("Voir le tableau de données filtré"):
        st.dataframe(df)

# ------------------------------------------------------------------
# Option 4 : évaluer l'application (formulaires)
# ------------------------------------------------------------------
elif st.session_state.page == "evaluer":
    st.header("Évaluer l'application")
    st.write("Merci de donner ton avis sur l'application en remplissant l'un des deux formulaires :")
    f1, f2 = st.columns(2)
    f1.link_button("Formulaire Kobo", LIEN_KOBO, use_container_width=True)
    f2.link_button("Formulaire Google Forms", LIEN_GOOGLE_FORMS, use_container_width=True)
