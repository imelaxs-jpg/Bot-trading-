import os
from datetime import datetime
from urllib.parse import quote
from urllib.request import urlopen
from zoneinfo import ZoneInfo
import pandas as pd
import yfinance as yf

# ==============================================================================
# PARTIE 1 : CONFIG
# ==============================================================================
WHATSAPP_PHONE = os.environ.get("WHATSAPP_PHONE", "22958857520")
CALLMEBOT_APIKEY = os.environ.get("CALLMEBOT_APIKEY", "5317762")

PAIRES = {
    "EUR/USD": "EURUSD=X",
    "GBP/USD": "GBPUSD=X",
    "XAU/USD": "GC=F",
}

FUSEAU_BENIN = ZoneInfo("Africa/Porto-Novo")  # UTC+1 (WAT)


def dans_mes_heures(maintenant: datetime) -> bool:
    """Vérifie si l'heure actuelle est dans tes créneaux (08h-12h ou 13h30-17h WAT)."""
    if maintenant.weekday() >= 5:
        return False
    minutes = maintenant.hour * 60 + maintenant.minute
    matin = (8 * 60) <= minutes <= (12 * 60)
    apres_midi = (13 * 60 + 30) <= minutes <= (17 * 60)
    return matin or apres_midi


# ==============================================================================
# PARTIE 2 : RÉCUPÉRATION DES BOUGIES
# ==============================================================================
def charger_bougies(ticker: str, intervalle: str, periode: str) -> pd.DataFrame:
    """Télécharge les bougies (Open, High, Low, Close) proprement."""
    df = yf.download(
        tickers=ticker, interval=intervalle, period=periode, progress=False
    )
    if df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return df[["Open", "High", "Low", "Close"]].dropna()


def ema(serie: pd.Series, periode: int) -> pd.Series:
    """Calcule une moyenne mobile exponentielle (EMA)."""
    return serie.ewm(span=periode, adjust=False).mean()


# ==============================================================================
# PARTIE 3 : TENDANCE (H4 / H1), ZONE (M15) ET ENTRÉE (M5)
# ==============================================================================
def tendance_bougie(df: pd.DataFrame) -> str | None:
    """Retourne 'HAUSSIER', 'BAISSIER' ou None selon EMA 20 vs EMA 50."""
    if len(df) < 55:
        return None
    cloturees = df.iloc[:-1]
    e20 = ema(cloturees["Close"], 20).iloc[-1]
    e50 = ema(cloturees["Close"], 50).iloc[-1]
    prix = cloturees["Close"].iloc[-1]
    if prix > e20 > e50:
        return "HAUSSIER"
    if prix < e20 < e50:
        return "BAISSIER"
    return None


def prix_dans_zone_m15(
    df_m15: pd.DataFrame, sens: str
) -> tuple[bool, float, float]:
    """Vérifie si le prix est dans la zone 50% - 61.8% du dernier mouvement M15."""
    if len(df_m15) < 25:
        return False, 0.0, 0.0
    mouvement = df_m15.iloc[-21:-1]
    bas = float(mouvement["Low"].min())
    haut = float(mouvement["High"].max())
    amplitude = haut - bas
    if amplitude <= 0:
        return False, 0.0, 0.0
    prix_actuel = float(df_m15["Close"].iloc[-1])
    if sens == "HAUSSIER":
        zone_bas = haut - 0.618 * amplitude
        zone_haut = haut - 0.50 * amplitude
        ok = zone_bas <= prix_actuel <= zone_haut
        return ok, zone_bas, zone_haut
    if sens == "BAISSIER":
        zone_bas = bas + 0.50 * amplitude
        zone_haut = bas + 0.618 * amplitude
        ok = zone_bas <= prix_actuel <= zone_haut
        return ok, zone_bas, zone_haut
    return False, 0.0, 0.0


def signal_entree_m5(df_m5: pd.DataFrame, sens: str) -> bool:
    """Vérifie un déclencheur simple sur la dernière bougie M5 clôturée."""
    if len(df_m5) < 4:
        return False
    avant_derniere = df_m5.iloc[-3]
    derniere = df_m5.iloc[-2]
    if sens == "HAUSSIER":
        corps = abs(float(derniere["Close"]) - float(derniere["Open"]))
        meche_basse = min(float(derniere["Open"]), float(derniere["Close"])) - float(
            derniere["Low"]
        )
        casse_haut = float(derniere["Close"]) > float(avant_derniere["High"])
        rejet_fort = float(derniere["Close"]) > float(derniere["Open"]) and (
            meche_basse >= corps * 1.2
        )
        return bool(casse_haut or rejet_fort)
    if sens == "BAISSIER":
        corps = abs(float(derniere["Close"]) - float(derniere["Open"]))
        meche_haute = float(derniere["High"]) - max(
            float(derniere["Open"]), float(derniere["Close"])
        )
        casse_bas = float(derniere["Close"]) < float(avant_derniere["Low"])
        rejet_fort = float(derniere["Close"]) < float(derniere["Open"]) and (
            meche_haute >= corps * 1.2
        )
        return bool(casse_bas or rejet_fort)
    return False


# ==============================================================================
# PARTIE 4 : ENVOI DE L'ALERTE WHATSAPP
# ==============================================================================
def envoyer_whatsapp(texte: str) -> None:
    """Envoie le message via CallMeBot."""
    if not WHATSAPP_PHONE or not CALLMEBOT_APIKEY:
        print("Numéro ou clé CallMeBot manquant.")
        return
    lien = (
        f"https://api.callmebot.com/whatsapp.php"
        f"?phone={quote(WHATSAPP_PHONE)}"
        f"&text={quote(texte)}"
        f"&apikey={quote(CALLMEBOT_APIKEY)}"
    )
    try:
        with urlopen(lien, timeout=15) as reponse:
            print("Envoi WhatsApp terminé (code):", reponse.status)
    except Exception as erreur:
        print("Erreur pendant l'envoi WhatsApp:", erreur)


# ==============================================================================
# PARTIE 5 : EXÉCUTION PRINCIPALE
# ==============================================================================
def lancer_scan() -> None:
    maintenant = datetime.now(FUSEAU_BENIN)
    print("Heure Bénin (WAT):", maintenant.strftime("%Y-%m-%d %H:%M"))
    if not dans_mes_heures(maintenant):
        print("Hors de tes heures d'alerte. Fin du scan.")
        return
    for nom_paire, ticker in PAIRES.items():
        df_h1_pour_h4 = charger_bougies(ticker, "1h", "30d")
        df_h1 = charger_bougies(ticker, "1h", "15d")
        df_m15 = charger_bougies(ticker, "15m", "5d")
        df_m5 = charger_bougies(ticker, "5m", "2d")
        if (
            df_h1_pour_h4.empty
            or df_h1.empty
            or df_m15.empty
            or df_m5.empty
        ):
            print(f"[{nom_paire}] Données manquantes pour le moment.")
            continue
        df_h4 = (
            df_h1_pour_h4.resample("4h")
            .agg({"Open": "first", "High": "max", "Low": "min", "Close": "last"})
            .dropna()
        )
        sens_h4 = tendance_bougie(df_h4)
        sens_h1 = tendance_bougie(df_h1)
        if not sens_h4 or sens_h4 != sens_h1:
            print(f"[{nom_paire}] Tendance H4/H1 non alignée.")
            continue
        sens = sens_h1
        en_zone, z_min, z_max = prix_dans_zone_m15(df_m15, sens)
        if not en_zone:
            print(f"[{nom_paire}] Prix pas encore dans la zone M15 ({sens}).")
            continue
        if signal_entree_m5(df_m5, sens):
            prix_now = float(df_m5["Close"].iloc[-1])
            alerte_2 = (
                f"NIVEAU 2 - ENTREE M5 PRETE ({nom_paire})\n"
                f"Sens : {sens}\n"
                f"Prix actuel : {prix_now:.5f}\n"
                f"Zone M15 : {z_min:.5f} - {z_max:.5f}\n"
                f"Heure WAT : {maintenant.strftime('%H:%M')}"
            )
            envoyer_whatsapp(alerte_2)
        else:
            alerte_1 = (
                f"NIVEAU 1 - ZONE M15 ATTEINTE ({nom_paire})\n"
                f"Sens : {sens}\n"
                f"Zone M15 : {z_min:.5f} - {z_max:.5f}\n"
                f"Heure WAT : {maintenant.strftime('%H:%M')}"
            )
            envoyer_whatsapp(alerte_1)


if __name__ == "__main__":
    lancer_scan()
