# Catalogue Moto-Trip

Trois tracés KML fournis par le porteur du projet, qui a confirmé l’autorisation de les republier dans Classic Trip. Les coordonnées LineString originales (cinq décimales) sont conservées sans simplification dans le catalogue JSON, encodées par différences entières longitude/latitude à 10⁻⁵ degré. Les points de passage sont nommés par localité, pas par adresse individuelle.

- Lac d’Annecy – Semnoz : 79,051 km, boucle fermée. Départ Doussard ou passages proches d’Annecy et de Talloires.
- Chablais – Faucigny – Aravis : 240,259 km, départ et arrivée Cruseilles, séparés de 692 m à vol d’oiseau. Aucune liaison ajoutée.
- Les Alpes sur deux jours : 508,376 km, Seynod à Annecy-le-Vieux, 8,049 km entre les extrémités à vol d’oiseau. Aucun retour ou découpage journalier inventé.

Les distances sont calculées sur la polyligne GPS (pas un calcul routier). Les suggestions de changement de cap ne sont pas des instructions routières validées. Les virages peuvent être détectés comme changements de cap et les carrefours manquants doivent être complétés manuellement. Circulation, restrictions saisonnières et praticabilité restent à contrôler. Les parcours ouverts ne sont pas repositionnés. Le catalogue CT74-001 conserve sa condition de validation indépendante.

Tests hors ligne : `node --test test_catalog.js`.
