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
WHATSAPP_PHONE = os.environ.get("WHATSAPP_PHONE", "22958857520") #[span_2](start_span)[span_2](end_span)
CALLMEBOT_APIKEY = os.environ.get("CALLMEBOT_APIKEY", "5317762") #[span_3](start_span)[span_3](end_span)

PAIRES = {
    "EUR/USD": "EURUSD=X", #[span_4](start_span)[span_4](end_span)
    "GBP/USD": "GBPUSD=X", #[span_5](start_span)[span_5](end_span)
    "XAU/USD": "GC=F", #[span_6](start_span)[span_6](end_span)
}

FUSEAU_BENIN = ZoneInfo("Africa/Porto-Novo")  # UTC+1 (WAT)[span_7](start_span)[span_7](end_span)


def dans_mes_heures(maintenant: datetime) -> bool:
    """Vérifie si l'heure actuelle est dans tes créneaux (08h-12h ou 13h30-17h WAT).""[span_8](start_span)"[span_8](end_span)
    if maintenant.weekday() >= 5: #[span_9](start_span)[span_9](end_span)
        return False #[span_10](start_span)[span_10](end_span)
    minutes = maintenant.hour * 60 + maintenant.minute #[span_11](start_span)[span_11](end_span)
    matin = (8 * 60) <= minutes <= (12 * 60) #[span_12](start_span)[span_12](end_span)
    apres_midi = (13 * 60 + 30) <= minutes <= (17 * 60) #[span_13](start_span)[span_13](end_span)
    return matin or apres_midi #[span_14](start_span)[span_14](end_span)


# ==============================================================================
# PARTIE 2 : RÉCUPÉRATION DES BOUGIES
# ==============================================================================
def charger_bougies(ticker: str, intervalle: str, periode: str) -> pd.DataFrame:
    """Télécharge les bougies (Open, High, Low, Close) proprement.""[span_15](start_span)"[span_15](end_span)
    df = yf.download(
        tickers=ticker, interval=intervalle, period=periode, progress=False #[span_16](start_span)[span_16](end_span)
    )
    if df.empty: #[span_17](start_span)[span_17](end_span)
        return pd.DataFrame() #[span_18](start_span)[span_18](end_span)
    if isinstance(df.columns, pd.MultiIndex): #[span_19](start_span)[span_19](end_span)
        df.columns = df.columns.get_level_values(0) #[span_20](start_span)[span_20](end_span)
    return df[["Open", "High", "Low", "Close"]].dropna() #[span_21](start_span)[span_21](end_span)


def ema(serie: pd.Series, periode: int) -> pd.Series:
    """Calcule une moyenne mobile exponentielle (EMA).""[span_22](start_span)"[span_22](end_span)
    return serie.ewm(span=periode, adjust=False).mean() #[span_23](start_span)[span_23](end_span)


# ==============================================================================
# PARTIE 3 : TENDANCE (H4 / H1), ZONE (M15) ET ENTRÉE (M5)
# ==============================================================================
def tendance_bougie(df: pd.DataFrame) -> str | None:
    """Retourne 'HAUSSIER', 'BAISSIER' ou None selon EMA 20 vs EMA 50.""[span_24](start_span)"[span_24](end_span)
    if len(df) < 55: #[span_25](start_span)[span_25](end_span)
        return None #[span_26](start_span)[span_26](end_span)
    cloturees = df.iloc[:-1] #[span_27](start_span)[span_27](end_span)
    e20 = ema(cloturees["Close"], 20).iloc[-1] #[span_28](start_span)[span_28](end_span)
    e50 = ema(cloturees["Close"], 50).iloc[-1] #[span_29](start_span)[span_29](end_span)
    prix = cloturees["Close"].iloc[-1] #[span_30](start_span)[span_30](end_span)
    if prix > e20 > e50: #[span_31](start_span)[span_31](end_span)
        return "HAUSSIER" #[span_32](start_span)[span_32](end_span)
    if prix < e20 < e50: #[span_33](start_span)[span_33](end_span)
        return "BAISSIER" #[span_34](start_span)[span_34](end_span)
    return None #[span_35](start_span)[span_35](end_span)


def prix_dans_zone_m15(
    df_m15: pd.DataFrame, sens: str
) -> tuple[bool, float, float]:
    """Vérifie si le prix est dans la zone 50% - 61.8% du dernier mouvement M15.""[span_36](start_span)"[span_36](end_span)
    if len(df_m15) < 25: #[span_37](start_span)[span_37](end_span)
        return False, 0.0, 0.0 #[span_38](start_span)[span_38](end_span)
    mouvement = df_m15.iloc[-21:-1] #[span_39](start_span)[span_39](end_span)
    bas = float(mouvement["Low"].min()) #[span_40](start_span)[span_40](end_span)
    haut = float(mouvement["High"].max()) #[span_41](start_span)[span_41](end_span)
    amplitude = haut - bas #[span_42](start_span)[span_42](end_span)
    if amplitude <= 0: #[span_43](start_span)[span_43](end_span)
        return False, 0.0, 0.0 #[span_44](start_span)[span_44](end_span)
    prix_actuel = float(df_m15["Close"].iloc[-1]) #[span_45](start_span)[span_45](end_span)
    if sens == "HAUSSIER": #[span_46](start_span)[span_46](end_span)
        zone_bas = haut - 0.618 * amplitude #[span_47](start_span)[span_47](end_span)
        zone_haut = haut - 0.50 * amplitude #[span_48](start_span)[span_48](end_span)
        ok = zone_bas <= prix_actuel <= zone_haut #[span_49](start_span)[span_49](end_span)
        return ok, zone_bas, zone_haut #[span_50](start_span)[span_50](end_span)
    if sens == "BAISSIER": #[span_51](start_span)[span_51](end_span)
        zone_bas = bas + 0.50 * amplitude #[span_52](start_span)[span_52](end_span)
        zone_haut = bas + 0.618 * amplitude #[span_53](start_span)[span_53](end_span)
        ok = zone_bas <= prix_actuel <= zone_haut #[span_54](start_span)[span_54](end_span)
        return ok, zone_bas, zone_haut #[span_55](start_span)[span_55](end_span)
    return False, 0.0, 0.0 #[span_56](start_span)[span_56](end_span)


def signal_entree_m5(df_m5: pd.DataFrame, sens: str) -> bool:
    """Vérifie un déclencheur simple sur la dernière bougie M5 clôturée.""[span_57](start_span)"[span_57](end_span)
    if len(df_m5) < 4: #[span_58](start_span)[span_58](end_span)
        return False #[span_59](start_span)[span_59](end_span)
    avant_derniere = df_m5.iloc[-3] #[span_60](start_span)[span_60](end_span)
    derniere = df_m5.iloc[-2] #[span_61](start_span)[span_61](end_span)
    if sens == "HAUSSIER": #[span_62](start_span)[span_62](end_span)
        corps = abs(float(derniere["Close"]) - float(derniere["Open"])) #[span_63](start_span)[span_63](end_span)
        meche_basse = min(float(derniere["Open"]), float(derniere["Close"])) - float(
            derniere["Low"] #[span_64](start_span)[span_64](end_span)
        )
        casse_haut = float(derniere["Close"]) > float(avant_derniere["High"]) #[span_65](start_span)[span_65](end_span)
        rejet_fort = float(derniere["Close"]) > float(derniere["Open"]) and (
            meche_basse >= corps * 1.2 #[span_66](start_span)[span_66](end_span)
        )
        return bool(casse_haut or rejet_fort) #[span_67](start_span)[span_67](end_span)
    if sens == "BAISSIER": #[span_68](start_span)[span_68](end_span)
        corps = abs(float(derniere["Close"]) - float(derniere["Open"])) #[span_69](start_span)[span_69](end_span)
        meche_haute = float(derniere["High"]) - max(
            float(derniere["Open"]), float(derniere["Close"]) #[span_70](start_span)[span_70](end_span)
        )
        casse_bas = float(derniere["Close"]) < float(avant_derniere["Low"]) #[span_71](start_span)[span_71](end_span)
        rejet_fort = float(derniere["Close"]) < float(derniere["Open"]) and (
            meche_haute >= corps * 1.2 #[span_72](start_span)[span_72](end_span)
        )
        return bool(casse_bas or rejet_fort) #[span_73](start_span)[span_73](end_span)
    return False #[span_74](start_span)[span_74](end_span)


# ==============================================================================
# PARTIE 4 : ENVOI DE L'ALERTE WHATSAPP
# ==============================================================================
def envoyer_whatsapp(texte: str) -> None:
    """Envoie le message via CallMeBot.""[span_75](start_span)"[span_75](end_span)
    if not WHATSAPP_PHONE or not CALLMEBOT_APIKEY: #[span_76](start_span)[span_76](end_span)
        print("Numéro ou clé CallMeBot manquant.")
        return
    lien = (
        f"https://api.callmebot.com/whatsapp.php" #[span_77](start_span)[span_77](end_span)
        f"?phone={quote(WHATSAPP_PHONE)}" #[span_78](start_span)[span_78](end_span)
        f"&text={quote(texte)}" #[span_79](start_span)[span_79](end_span)
        f"&apikey={quote(CALLMEBOT_APIKEY)}" #[span_80](start_span)[span_80](end_span)
    )
    try:
        with urlopen(lien, timeout=15) as reponse: #[span_81](start_span)[span_81](end_span)
            print("Envoi WhatsApp terminé (code):", reponse.status) #[span_82](start_span)[span_82](end_span)
    except Exception as erreur:
        print("Erreur pendant l'envoi WhatsApp:", erreur) #[span_83](start_span)[span_83](end_span)


# ==============================================================================
# PARTIE 5 : EXÉCUTION PRINCIPALE
# ==============================================================================
def lancer_scan() -> None:
    maintenant = datetime.now(FUSEAU_BENIN) #[span_84](start_span)[span_84](end_span)
    print("Heure Bénin (WAT):", maintenant.strftime("%Y-%m-%d %H:%M")) #[span_85](start_span)[span_85](end_span)
    if not dans_mes_heures(maintenant): #[span_86](start_span)[span_86](end_span)
        print("Hors de tes heures d'alerte. Fin du scan.") #[span_87](start_span)[span_87](end_span)
        return #[span_88](start_span)[span_88](end_span)
    for nom_paire, ticker in PAIRES.items(): #[span_89](start_span)[span_89](end_span)
        df_h1_pour_h4 = charger_bougies(ticker, "1h", "30d") #[span_90](start_span)[span_90](end_span)
        df_h1 = charger_bougies(ticker, "1h", "15d") #[span_91](start_span)[span_91](end_span)
        df_m15 = charger_bougies(ticker, "15m", "5d") #[span_92](start_span)[span_92](end_span)
        df_m5 = charger_bougies(ticker, "5m", "2d") #[span_93](start_span)[span_93](end_span)
        if (
            df_h1_pour_h4.empty #[span_94](start_span)[span_94](end_span)
            or df_h1.empty #[span_95](start_span)[span_95](end_span)
            or df_m15.empty #[span_96](start_span)[span_96](end_span)
            or df_m5.empty #[span_97](start_span)[span_97](end_span)
        ):
            print(f"[{nom_paire}] Données manquantes pour le moment.") #[span_98](start_span)[span_98](end_span)
            continue #[span_99](start_span)[span_99](end_span)
        df_h4 = (
            df_h1_pour_h4.resample("4h") #[span_100](start_span)[span_100](end_span)
            .agg({"Open": "first", "High": "max", "Low": "min", "Close": "last"}) #[span_101](start_span)[span_101](end_span)
            .dropna() #[span_102](start_span)[span_102](end_span)
        )
        sens_h4 = tendance_bougie(df_h4) #[span_103](start_span)[span_103](end_span)
        sens_h1 = tendance_bougie(df_h1) #[span_104](start_span)[span_104](end_span)
        if not sens_h4 or sens_h4 != sens_h1: #[span_105](start_span)[span_105](end_span)
            print(f"[{nom_paire}] Tendance H4/H1 non alignée.") #[span_106](start_span)[span_106](end_span)
            continue #[span_107](start_span)[span_107](end_span)
        sens = sens_h1 #[span_108](start_span)[span_108](end_span)
        en_zone, z_min, z_max = prix_dans_zone_m15(df_m15, sens) #[span_109](start_span)[span_109](end_span)
        if not en_zone: #[span_110](start_span)[span_110](end_span)
            print(f"[{nom_paire}] Prix pas encore dans la zone M15 ({sens}).") #[span_111](start_span)[span_111](end_span)
            continue #[span_112](start_span)[span_112](end_span)
        if signal_entree_m5(df_m5, sens): #[span_113](start_span)[span_113](end_span)
            prix_now = float(df_m5["Close"].iloc[-1]) #[span_114](start_span)[span_114](end_span)
            alerte_2 = (
                f"NIVEAU 2 - ENTREE M5 PRETE ({nom_paire})\n" #[span_115](start_span)[span_115](end_span)
                f"Sens : {sens}\n" #[span_116](start_span)[span_116](end_span)
                f"Prix actuel : {prix_now:.5f}\n" #[span_117](start_span)[span_117](end_span)
                f"Zone M15 : {z_min:.5f} - {z_max:.5f}\n" #[span_118](start_span)[span_118](end_span)
                f"Heure WAT : {maintenant.strftime('%H:%M')}" #[span_119](start_span)[span_119](end_span)
            )
            envoyer_whatsapp(alerte_2) #[span_120](start_span)[span_120](end_span)
        else:
            alerte_1 = (
                f"NIVEAU 1 - ZONE M15 ATTEINTE ({nom_paire})\n" #[span_121](start_span)[span_121](end_span)
                f"Sens : {sens}\n" #[span_122](start_span)[span_122](end_span)
                f"Zone M15 : {z_min:.5f} - {z_max:.5f}\n" #[span_123](start_span)[span_123](end_span)
                f"Heure WAT : {maintenant.strftime('%H:%M')}" #[span_124](start_span)[span_124](end_span)
            )
            envoyer_whatsapp(alerte_1) #[span_125](start_span)[span_125](end_span)


if __name__ == "__main__":
    lancer_scan() #[span_126](start_span)[span_126](end_span)
