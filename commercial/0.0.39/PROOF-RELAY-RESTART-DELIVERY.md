# Relais HTTPS et délivrance après redémarrage privé

Base revue : `ba89a5766ece1a25d9f8ff3263765928c7a7fce6`. Linux x86_64, CPython 3.12.14, cryptography 46.0.4. Les empreintes Git de live_webhook_relay.py, live_private_start.py, live_webhook_http.py, live_webhooks.py et live_browser_delivery.py ont été comparées à la base privée GitHub et correspondent.

Le test en boucle locale utilise les vrais relais et récepteur TLS, avec un processus privé distinct et des fixtures de paiement et d'identité synthétiques. Il vérifie qu'une licence n'est pas délivrée avant le reçu, que le mauvais jeton de relais et la signature de l'autre environnement sont refusés (403 et 400), et qu'un événement valide est accepté (204). Le processus est arrêté après l'accusé : le relais renvoie 503 pendant l'indisponibilité. Le second processus rouvre le même SQLite, accepte la répétition (204) et laisse un seul reçu. Le parcours fixture délivre une seule licence, télécharge l'archive à l'empreinte attendue puis refuse le téléchargement après révocation (401). Checkout reste fermé.

```sh
cd commercial/0.0.39
python -m pip install -r requirements.txt
python -m unittest -v test_live_relay_restart_delivery
python -m unittest discover -v
```

Résultat ciblé : 1 test réussi. Suite complète : 461 tests réussis, 58,060 s. SHA-256 du journal local : `57df4b091e2d04ffaa0268c85e68393eaeb545d6b7f88465415aae3305988787`.

Limite : le connecteur Render confirme que les deux déploiements précédents sont restés actifs. Ce test ne valide pas la route publique déployée, la délivrance sur Render, ni un événement ou paiement Stripe réel. Aucun déploiement ni réglage modifié.
