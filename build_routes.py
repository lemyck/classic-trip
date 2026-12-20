"""Génération préparatoire, à exécuter avec un serveur OSRM automobile.
Usage: python build_routes.py https://serveur-osrm
Vérifier manuellement le résultat avant publication.
"""
import json, sys, urllib.request, urllib.parse, urllib.error, os, math
from pathlib import Path
points = [
 ("Annecy",6.129,45.899),("Talloires",6.214179,45.846674),
 ("Col de la Forclaz",6.244692,45.808549),("Doussard",6.228739,45.781336),
 # Point intermédiaire expérimental sur la D10 (CAUE 74, UP01-L04).
 # https://observatoire.paysages.caue74.fr/observatoire/d10-la-chapelle-saint-maurice/
 ("La Chapelle-Saint-Maurice",6.1479,45.7812),
 ("Col de Leschaux",6.131678,45.771834),("Sévrier",6.140206,45.864209)]
def instruction(m):
    t=m.get("type",""); d=m.get("modifier","")
    if t in ("roundabout","rotary","roundabout turn"):
        n=m.get("exit")
        return f"Rond-point : prendre la sortie {n}" if n else "Rond-point : sortie à vérifier"
    if t in ("exit roundabout","exit rotary"): return "Quitter le rond-point"
    return {"left":"Tourner à gauche","right":"Tourner à droite","slight left":"Obliquer à gauche","slight right":"Obliquer à droite","sharp left":"Virage serré à gauche","sharp right":"Virage serré à droite","straight":"Continuer tout droit","uturn":"Faire demi-tour"}.get(d,t)
def candidate_points():
    """Allow diagnostic experiments without changing the reference itinerary."""
    overrides=json.loads(os.environ.get("CT74_WAYPOINT_OVERRIDES","{}"))
    if not isinstance(overrides,dict) or set(overrides)-{p[0] for p in points}:
        raise ValueError("Points de passage inconnus")
    result=[]
    for name,x,y in points:
        if name in overrides:
            x,y=map(float,overrides[name])
            if not (math.isfinite(x) and math.isfinite(y) and 6.0<x<6.4 and 45.6<y<46.0):
                raise ValueError("Coordonnées hors secteur : "+name)
        result.append((name,x,y))
    return result

def road_inventory(route):
    return [{"from":i,"road":s.get("name",""),"ref":s.get("ref",""),
             "distance_m":s.get("distance"),"location":s.get("maneuver",{}).get("location"),
             "classes":sorted({c for j in s.get("intersections",[]) for c in j.get("classes",[])})}
            for i,leg in enumerate(route["legs"]) for s in leg["steps"]]

def reverse_edges(route):
    """Flag exact reversed geometry edges (not a complete overlap detector)."""
    seen=set()
    issues=[]
    for a,b in zip(route["geometry"]["coordinates"],route["geometry"]["coordinates"][1:]):
        a,b=tuple(a),tuple(b)
        if a==b:
            continue
        if (b,a) in seen:
            issues.append({"type":"reverse_edge","location":list(a),"end":list(b)})
        seen.add((a,b))
    return issues

def main():
    points=candidate_points()
    base=sys.argv[1].rstrip("/")
    coords=";".join(f"{x},{y}" for _,x,y in points+[points[0]])
    suffix="/route/v1/driving/"+coords+"?steps=true&overview=full&geometries=geojson&continue_straight=true&annotations=true&exclude=motorway"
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
        # Diagnostic only: this response must never be treated as a validated route.
        request=urllib.request.Request(base+suffix.replace("&exclude=motorway",""),headers={"User-Agent":"ClassicTrip/1.0 (github.com/lemyck/classic-trip)"})
        with urllib.request.urlopen(request,timeout=60) as f: diagnostic=json.load(f)
        if diagnostic.get("code")!="Ok": raise RuntimeError(str(diagnostic))
        candidate=diagnostic["routes"][0]
        issues=[]
        for i,leg in enumerate(candidate["legs"]):
            for step in leg["steps"]:
                m=step["maneuver"]
                classes=sorted({cl for intersection in step.get("intersections",[]) for cl in intersection.get("classes",[])})
                if m.get("modifier")=="uturn" or "motorway" in classes:
                    issues.append({"from":points[i][0],"to":points[(i+1)%len(points)][0],"road":step.get("name"),"location":m.get("location"),"modifier":m.get("modifier"),"classes":classes})
        issues.extend(reverse_edges(candidate))
        report={"validated":False,"motorway_exclusion_guaranteed":False,"issues":issues,"waypoints":diagnostic.get("waypoints",[]),"geometry":candidate["geometry"],"distance_km":candidate["distance"]/1000,"errors":errors,"requested_points":points,"roads":road_inventory(candidate),"osm_nodes_by_leg":[leg.get("annotation",{}).get("nodes",[]) for leg in candidate["legs"]]}
        Path("CT74-001.diagnostic.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        print(json.dumps({k:v for k,v in report.items() if k not in ("geometry","osm_nodes_by_leg")},ensure_ascii=False))
        raise RuntimeError("Diagnostic uniquement : exclusion des autoroutes non garantie")
    route=data["routes"][0]
    if len(route["legs"]) != len(points):
        raise RuntimeError("Nombre de tronçons inattendu")
    issues=[]
    for i, leg in enumerate(route["legs"]):
        for step in leg["steps"]:
            classes = {cl for intersection in step.get("intersections", []) for cl in intersection.get("classes", [])}
            if "motorway" in classes or step["maneuver"].get("modifier") == "uturn":
                issues.append({"from":points[i][0],"to":points[(i+1)%len(points)][0],
                    "road":step.get("name"),"location":step["maneuver"].get("location"),
                    "modifier":step["maneuver"].get("modifier"),"classes":sorted(classes)})
    issues.extend(reverse_edges(route))
    if issues:
        report={"validated":False,"motorway_exclusion_requested":True,
                "routing_server":server,"issues":issues,"waypoints":data.get("waypoints",[]),
                "geometry":route["geometry"],"distance_km":route["distance"]/1000,"errors":errors,"requested_points":points,"roads":road_inventory(route),"osm_nodes_by_leg":[leg.get("annotation",{}).get("nodes",[]) for leg in route["legs"]]}
        Path("CT74-001.diagnostic.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        raise RuntimeError("Tracé rejeté : consulter CT74-001.diagnostic.json")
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
    # La Chapelle is a routing constraint, not an application stage.
    # Preserve its arrival as an explicit intermediate instruction and retain
    # every partial distance; only the application stage boundary disappears.
    via = next(i for i, leg in enumerate(legs) if leg["to"] == "La Chapelle-Saint-Maurice")
    first, second = legs[via:via+2]
    if second["from"] != first["to"] or second["to"] != "Col de Leschaux":
        raise RuntimeError("Jonction D10 inattendue")
    intermediate = first["steps"][-1]
    if intermediate["maneuver"]["type"] != "arrive":
        raise RuntimeError("Manœuvre intermédiaire manquante")
    intermediate["maneuver"] = dict(intermediate["maneuver"], type="notification")
    intermediate["instruction"] = "Passage : La Chapelle-Saint-Maurice"
    legs[via:via+2] = [{"from":first["from"], "to":second["to"],
                        "steps":first["steps"]+second["steps"],
                        "distance":first["distance"]+second["distance"]}]
    if len(legs) != 6 or any(l["to"] != legs[(i+1)%6]["from"] for i,l in enumerate(legs)):
        raise RuntimeError("Boucle applicative incohérente")
    if any(abs(sum(s["distance"] for s in l["steps"])-l["distance"]) > .1 for l in legs):
        raise RuntimeError("Distances partielles incohérentes")
    if abs(sum(s["distance"] for l in legs for s in l["steps"])-route["distance"]/1000) > .1:
        raise RuntimeError("Distance totale incohérente")
    result={"id":"CT74-001","name":"Le balcon du lac","validated":False,"routing_server":server,"requested_points":points,"roads":road_inventory(route),"osm_nodes_by_leg":[leg.get("annotation",{}).get("nodes",[]) for leg in route["legs"]],"attribution":"© OpenStreetMap contributors; routing by OSRM","distance":route["distance"]/1000,"geometry":route["geometry"],"legs":legs}
    Path("CT74-001.draft.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
if __name__=="__main__": main()
