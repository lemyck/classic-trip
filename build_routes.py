"""Génération préparatoire, à exécuter avec un serveur OSRM automobile.
Usage: python build_routes.py https://serveur-osrm
Vérifier manuellement le résultat avant publication.
"""
import json, sys, urllib.request, urllib.parse, urllib.error
from pathlib import Path
points = [
 ("Annecy",6.129,45.899),("Talloires",6.214,45.840),
 ("Col de la Forclaz",6.244,45.808),("Doussard",6.221,45.775),
 ("Col de Leschaux",6.126,45.770),("Sévrier",6.140,45.864)]
def instruction(m):
    t=m.get("type",""); d=m.get("modifier","")
    if t in ("roundabout","rotary","roundabout turn"):
        n=m.get("exit")
        return f"Rond-point : prendre la sortie {n}" if n else "Rond-point : sortie à vérifier"
    if t in ("exit roundabout","exit rotary"): return "Quitter le rond-point"
    return {"left":"Tourner à gauche","right":"Tourner à droite","slight left":"Obliquer à gauche","slight right":"Obliquer à droite","sharp left":"Virage serré à gauche","sharp right":"Virage serré à droite","straight":"Continuer tout droit","uturn":"Faire demi-tour"}.get(d,t)
def main():
    base=sys.argv[1].rstrip("/")
    coords=";".join(f"{x},{y}" for _,x,y in points+[points[0]])
    suffix="/route/v1/driving/"+coords+"?steps=true&overview=full&geometries=geojson&continue_straight=true&exclude=motorway"
    # Never silently remove the exclusion when a public server rejects it.
    servers=[base]
    if base=="https://router.project-osrm.org":
        servers.append("https://routing.openstreetmap.de/routed-car")
    errors=[]
    for server in servers:
        try:
            request=urllib.request.Request(server+suffix,headers={"User-Agent":"ClassicTrip/1.0 (github.com/lemyck/classic-trip)"})
            with urllib.request.urlopen(request,timeout=60) as f: data=json.load(f)
            if data.get("code")!="Ok": raise RuntimeError(str(data))
            print("Moteur de routage :",server)
            break
        except (urllib.error.URLError,RuntimeError,ValueError) as e:
            detail=e.read().decode(errors="replace") if isinstance(e,urllib.error.HTTPError) else str(e)
            errors.append(f"{server}: {detail}")
            print(errors[-1])
    else:
        raise RuntimeError("Aucun moteur n’a accepté l’exclusion des autoroutes : "+"; ".join(errors))
    route=data["routes"][0]
    if len(route["legs"]) != len(points):
        raise RuntimeError("Nombre de tronçons inattendu")
    for i, leg in enumerate(route["legs"]):
        for step in leg["steps"]:
            if step["maneuver"].get("modifier") == "uturn":
                raise RuntimeError(f"Demi-tour détecté : {points[i][0]} → {points[(i+1)%len(points)][0]} ; ajuster les points de passage")
    legs=[]
    for i,leg in enumerate(route["legs"]):
        steps=[]; pending=0
        for s in leg["steps"]:
            m=s["maneuver"]; t=m["type"]
            if t not in ("depart","notification","new name","exit roundabout","exit rotary"):
                steps.append({"distance":pending/1000,"instruction":"Arrivée au point de passage" if t=="arrive" else instruction(m),"maneuver":m,"road":s.get("name","")})
                pending=0
            pending+=s["distance"]
        legs.append({"from":points[i][0],"to":points[(i+1)%len(points)][0],"steps":steps,"distance":leg["distance"]/1000})
    result={"id":"CT74-001","name":"Le balcon du lac","validated":False,"routing_server":server,"attribution":"© OpenStreetMap contributors; routing by OSRM","distance":route["distance"]/1000,"geometry":route["geometry"],"legs":legs}
    Path("CT74-001.draft.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
if __name__=="__main__": main()
