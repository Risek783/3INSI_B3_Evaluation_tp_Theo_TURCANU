# Test de performance — choix de l'outil

## Outil retenu : Apache JMeter

JMeter est l'outil de test de charge vu en cours. Il est nativement orienté
**HTTP** : le plan de test cible donc l'API du frontend web (`bacterie.jmx`),
point d'entrée applicatif de la solution.

Charger cette API est le scénario le plus représentatif d'un usage réel, car
chaque requête HTTP déclenche toute la chaîne en aval :

    frontend web  →  appel gRPC vers le pod-état  →  mise à jour des métriques Prometheus

On mesure ainsi la performance du **système complet** plutôt que celle d'un
maillon isolé.

Le plan `bacterie.jmx` simule des utilisateurs qui lisent l'état courant de la
bactérie puis provoquent des transitions autorisées
(`stable → hypertrophie → stable`).

## Exécution

Mode non-GUI (recommandé pour un test de charge) :

    jmeter -n -t perf/bacterie.jmx -l perf/results.jtl \
           -Jhost=<ip> -Jport=<port> -Jthreads=100 -Jrampup=10 -Jloops=20

    # Génération du rapport HTML
    jmeter -g perf/results.jtl -o perf/report

Paramètres surchargeables : `host`, `port`, `threads`, `rampup`, `loops`.

> Sous Minikube, récupérer l'IP et le port du frontend avec :
> `minikube service web -n bacterie --url`
