"""Interface principal em português, inglês, espanhol, francês e alemão.
As saídas nativas conservam o idioma do Windows; alguns detalhes técnicos em PT-BR.
"""
from PySide6.QtCore import QLocale
from sistema import DATA

IDIOMAS={"auto":"Automático / Automatic","pt":"Português","en":"English","es":"Español","fr":"Français","de":"Deutsch"}
try:
    ESCOLHA=(DATA/"idioma.txt").read_text(encoding="utf8").strip()
except OSError:
    ESCOLHA="auto"
if ESCOLHA not in IDIOMAS: ESCOLHA="auto"
IDIOMA=QLocale.system().name().split("_")[0] if ESCOLHA=="auto" else ESCOLHA
if IDIOMA not in IDIOMAS or IDIOMA=="auto": IDIOMA="pt"
T={}
for linha in """Início|Home|Inicio|Accueil|Start
Diagnóstico|Diagnostics|Diagnóstico|Diagnostic|Diagnose
Limpeza|Cleanup|Limpieza|Nettoyage|Bereinigung
Otimização|Optimization|Optimización|Optimisation|Optimierung
Rede|Network|Red|Réseau|Netzwerk
Programas|Apps|Programas|Applications|Programme
Ferramentas|Tools|Herramientas|Outils|Werkzeuge
Histórico|History|Historial|Historique|Verlauf
Configurações|Settings|Configuración|Paramètres|Einstellungen
Sobre|About|Acerca de|À propos|Über
Painel de controle|Dashboard|Panel de control|Tableau de bord|Übersicht
Buscar e favoritos|Search and favorites|Buscar y favoritos|Recherche et favoris|Suche und Favoriten
Hardware e monitoramento|Hardware and monitoring|Hardware y monitoreo|Matériel et suivi|Hardware und Überwachung
Acesso rápido e otimização|Quick access|Acceso rápido|Accès rapide|Schnellzugriff
Pronto|Ready|Listo|Prêt|Bereit
Aguardando|Waiting|Esperando|En attente|Warten
Memória RAM|RAM memory|Memoria RAM|Mémoire RAM|Arbeitsspeicher
Armazenamento|Storage|Almacenamiento|Stockage|Speicher
Hardware|Hardware|Hardware|Matériel|Hardware
Verificar SFC|Check system files|Verificar archivos|Vérifier les fichiers|Systemdateien prüfen
Reparar SFC|Repair system files|Reparar archivos|Réparer les fichiers|Systemdateien reparieren
Verificar DISM|Check Windows image|Verificar imagen|Vérifier l’image|Windows-Abbild prüfen
Reparar DISM|Repair Windows image|Reparar imagen|Réparer l’image|Windows-Abbild reparieren
Verificar disco|Check disk|Verificar disco|Vérifier le disque|Datenträger prüfen
Confiabilidade|Reliability|Confiabilidad|Fiabilité|Zuverlässigkeit
Eventos|Events|Eventos|Événements|Ereignisse
Informações do sistema|System information|Información del sistema|Informations système|Systeminformationen
DirectX • diagnóstico|DirectX diagnostics|Diagnóstico DirectX|Diagnostic DirectX|DirectX-Diagnose
Ativação|Activation|Activación|Activation|Aktivierung
Segurança|Security|Seguridad|Sécurité|Sicherheit
Verificação rápida|Quick scan|Análisis rápido|Analyse rapide|Schnellscan
Ponto de restauração|Restore point|Punto de restauración|Point de restauration|Wiederherstellungspunkt
Versão do Windows|Windows version|Versión de Windows|Version de Windows|Windows-Version
Saúde dos discos|Disk health|Salud de discos|Santé des disques|Datenträgerzustand
Remover malware|Remove malware|Eliminar malware|Supprimer les malwares|Malware entfernen
Limpeza completa|Full cleanup|Limpieza completa|Nettoyage complet|Vollständige Bereinigung
Arquivos temporários|Temporary files|Archivos temporales|Fichiers temporaires|Temporäre Dateien
Pasta temporária|Temp folder|Carpeta temporal|Dossier temporaire|Temp-Ordner
Temporários Windows|Windows temp files|Temporales de Windows|Temporaires Windows|Windows-Temp
Limpeza de disco|Disk cleanup|Limpieza de disco|Nettoyage du disque|Datenträgerbereinigung
Esvaziar lixeira|Empty recycle bin|Vaciar papelera|Vider la corbeille|Papierkorb leeren
Cache da Store|Store cache|Caché de Store|Cache du Store|Store-Cache
Pasta Prefetch|Prefetch folder|Carpeta Prefetch|Dossier Prefetch|Prefetch-Ordner
Analisar armazenamento|Analyze storage|Analizar almacenamiento|Analyser le stockage|Speicher analysieren
Limpeza seletiva|Selective cleanup|Limpieza selectiva|Nettoyage sélectif|Selektive Bereinigung
Corrigir referências do registro|Fix registry references|Corregir registro|Corriger le registre|Registry-Einträge korrigieren
Iniciar análise|Start scan|Iniciar análisis|Lancer l’analyse|Analyse starten
Analisar registro do Windows|Scan Windows registry|Analizar registro de Windows|Analyser le registre Windows|Windows-Registrierung analysieren
Inicialização|Startup apps|Inicio automático|Démarrage|Autostart
Planos de energia|Power plans|Planes de energía|Modes d’alimentation|Energiesparpläne
Tela e suspensão|Screen and sleep|Pantalla y suspensión|Écran et veille|Bildschirm und Standby
Diagnóstico energético|Power diagnostics|Diagnóstico energético|Diagnostic énergie|Energiediagnose
Modo de Jogo|Game mode|Modo de juego|Mode Jeu|Spielmodus
Gráficos e HAGS|Graphics settings|Configuración gráfica|Paramètres graphiques|Grafikeinstellungen
Hibernação|Hibernation|Hibernación|Hibernation|Ruhezustand
Verificar e Reparar Windows|Check and repair Windows|Verificar y reparar Windows|Vérifier et réparer Windows|Windows prüfen und reparieren
Manutenção personalizada|Custom maintenance|Mantenimiento personalizado|Maintenance personnalisée|Eigene Wartung
Avaliar desempenho do computador|Assess computer performance|Evaluar rendimiento del equipo|Évaluer les performances du PC|Computerleistung bewerten
Reparar barra de tarefas|Repair taskbar|Reparar barra de tareas|Réparer la barre des tâches|Taskleiste reparieren
Atualizar ícones|Refresh icons|Actualizar iconos|Actualiser les icônes|Symbole aktualisieren
Estatísticas|Statistics|Estadísticas|Statistiques|Statistiken
Limpar cache DNS|Clear DNS cache|Limpiar caché DNS|Vider le cache DNS|DNS-Cache leeren
Rotas de rede|Network routes|Rastrear ruta|Tracer la route|Route verfolgen
Conexões ativas|Active connections|Conexiones activas|Connexions actives|Aktive Verbindungen
Propriedades avançadas|Advanced properties|Propiedades avanzadas|Propriétés avancées|Erweiterte Eigenschaften
Adaptadores de rede|Network adapters|Adaptadores de red|Cartes réseau|Netzwerkadapter
Informações de rede|Network information|Información de red|Informations réseau|Netzwerkinformationen
Diagnosticar rede|Network diagnostics|Diagnosticar red|Diagnostic réseau|Netzwerkdiagnose
Consultar senhas Wi-Fi|Saved Wi-Fi passwords|Contraseñas Wi-Fi|Mots de passe Wi-Fi|WLAN-Passwörter
Desinstalar programas|Uninstall apps|Desinstalar programas|Désinstaller|Programme deinstallieren
Programas instalados|Installed apps|Programas instalados|Applications installées|Installierte Programme
Instalar aplicativos|Install apps|Instalar aplicaciones|Installer des applications|Programme installieren
Instalar com WinGet|Install with WinGet|Instalar con WinGet|Installer avec WinGet|Mit WinGet installieren
Atualizar com WinGet|Update with WinGet|Actualizar con WinGet|Mettre à jour avec WinGet|Mit WinGet aktualisieren
Gerenciar aplicativos|Manage apps|Administrar aplicaciones|Gérer les applications|Programme verwalten
Detalhes dos aplicativos|App details|Detalles de programas|Détails des applications|Programmdetails
Desinstalar com WinGet|Uninstall with WinGet|Desinstalar con WinGet|Désinstaller avec WinGet|Mit WinGet deinstallieren
Revisar resíduos de aplicativos|Review app leftovers|Revisar residuos|Vérifier les résidus|Programmreste prüfen
Gerenciador de tarefas|Task manager|Administrador de tareas|Gestionnaire des tâches|Task-Manager
Dispositivos|Devices|Dispositivos|Périphériques|Geräte
Recursos|Resource monitor|Monitor de recursos|Moniteur de ressources|Ressourcenmonitor
Serviços|Services|Servicios|Services|Dienste
Agendador|Task scheduler|Programador de tareas|Planificateur|Aufgabenplanung
Recursos opcionais|Optional features|Características opcionales|Fonctionnalités facultatives|Optionale Features
Agendar desligamento|Schedule shutdown|Programar apagado|Planifier l’arrêt|Herunterfahren planen
Cancelar desligamento|Cancel shutdown|Cancelar apagado|Annuler l’arrêt|Herunterfahren abbrechen
Atualizar DirectX|Update DirectX|Actualizar DirectX|Mettre à jour DirectX|DirectX aktualisieren
Instalador DirectX|DirectX installer|Instalador DirectX|Installation DirectX|DirectX-Installation
Painel de Controle|Control panel|Panel de control|Panneau de configuration|Systemsteuerung
Propriedades do sistema|System properties|Propiedades del sistema|Propriétés système|Systemeigenschaften
Configurações do mouse|Mouse settings|Configuración del ratón|Paramètres de la souris|Mauseinstellungen
Privacidade do Windows e Office|Windows and Office privacy|Privacidad de Windows y Office|Confidentialité Windows et Office|Windows- und Office-Datenschutz
Aplicativos nativos|Built-in apps|Aplicaciones nativas|Applications intégrées|Integrierte Apps
Som|Sound|Sonido|Son|Sound
Políticas de grupo|Windows policies|Directivas de Windows|Stratégies Windows|Windows-Richtlinien
Políticas do Windows|Windows policies|Directivas de Windows|Stratégies Windows|Windows-Richtlinien
Compartilhamento de atualizações|Update sharing|Compartir actualizaciones|Partage des mises à jour|Updatefreigabe
Limite de downloads em segundo plano|Background download limit|Límite de descargas en segundo plano|Limite de téléchargement en arrière-plan|Limit für Hintergrunddownloads
Horário ativo|Active hours|Horas activas|Heures d'activité|Nutzungszeit
Evitar reinicializações automáticas|Avoid automatic restarts|Evitar reinicios automáticos|Éviter les redémarrages automatiques|Automatische Neustarts vermeiden
Buscar arquivos|Find files|Buscar archivos|Rechercher des fichiers|Dateien suchen
Identificar arquivos bloqueados|Unlock files|Desbloquear archivos|Déverrouiller les fichiers|Dateien entsperren
Desbloquear arquivo|Unlock file|Desbloquear archivo|Déverrouiller le fichier|Datei entsperren
Somente servidores Microsoft (sem compartilhamento)|Microsoft servers only (no sharing)|Solo servidores Microsoft (sin compartir)|Serveurs Microsoft uniquement (sans partage)|Nur Microsoft-Server (keine Freigabe)
Somente rede local (sem internet)|Local network only (no internet)|Solo red local (sin internet)|Réseau local uniquement (sans Internet)|Nur lokales Netzwerk (kein Internet)
Rede local e internet|Local network and internet|Red local e internet|Réseau local et Internet|Lokales Netzwerk und Internet
Restaurar configurações originais|Restore original settings|Restaurar configuración original|Rétablir les paramètres d'origine|Originaleinstellungen wiederherstellen
Editor completo|Full editor|Editor completo|Éditeur complet|Vollständiger Editor
Conversor de arquivos|File converter|Conversor de archivos|Convertisseur de fichiers|Dateikonverter
Renomear arquivos em lote|Batch rename files|Renombrar archivos por lotes|Renommer les fichiers par lots|Dateien stapelweise umbenennen
Dispositivos da rede local|Local network devices|Dispositivos de red local|Appareils du réseau local|Lokale Netzwerkgeräte
Testar teclado e mouse|Test keyboard and mouse|Probar teclado y ratón|Tester le clavier et la souris|Tastatur und Maus testen
Gerar QR Code|Create QR code|Generar código QR|Créer un code QR|QR-Code erstellen
Vídeos e áudios|YouTube MP3/MP4|YouTube MP3/MP4|YouTube MP3/MP4|YouTube MP3/MP4
Baixar vídeos e músicas do YouTube|Download YouTube videos and music|Descargar vídeos y música de YouTube|Télécharger des vidéos et de la musique YouTube|YouTube-Videos und Musik herunterladen
Navegação privada com Tor|Tor Browser|Navegación Tor|Navigation Tor|Tor-Browser
Recuperar arquivos apagados|Recover deleted files|Recuperar archivos|Récupérer les fichiers|Gelöschte Dateien wiederherstellen
Pasta do aplicativo|App folder|Carpeta de programa|Dossier de l’application|Programmordner
Ferramentas locais|Local tools|Herramientas locales|Outils locaux|Lokale Werkzeuge
Dados e histórico|Data and history|Datos e historial|Données et historique|Daten und Verlauf
Copiar|Copy|Copiar|Copier|Kopieren
Fechar|Close|Cerrar|Fermer|Schließen
Cancelar|Cancel|Cancelar|Annuler|Abbrechen
Continuar|Continue|Continuar|Continuer|Fortfahren
Exportar TXT|Export TXT|Exportar TXT|Exporter TXT|TXT exportieren
Idioma|Language|Idioma|Langue|Sprache
Salvar idioma|Save language|Guardar idioma|Enregistrer la langue|Sprache speichern
Confirmar operação|Confirm operation|Confirmar operación|Confirmer l’opération|Vorgang bestätigen
Ver mais|Show more|Ver más|Voir plus|Mehr anzeigen
Limpar seleção|Clear selection|Limpiar selección|Effacer la sélection|Auswahl löschen
Pesquisar no WinGet|Search WinGet|Buscar en WinGet|Rechercher dans WinGet|WinGet durchsuchen
Todas as categorias|All categories|Todas las categorías|Toutes les catégories|Alle Kategorien
Somente favoritas|Favorites only|Solo favoritos|Favoris uniquement|Nur Favoriten
Abrir ferramenta|Open tool|Abrir herramienta|Ouvrir l’outil|Werkzeug öffnen
Verificar atualizações|Check for updates|Buscar actualizaciones|Rechercher des mises à jour|Nach Updates suchen
Atualizações do WinOptimus|WinOptimus updates|Actualizaciones de WinOptimus|Mises à jour WinOptimus|WinOptimus-Updates
Versão instalada|Installed version|Versión instalada|Version installée|Installierte Version
Atualizar agora|Update now|Actualizar ahora|Mettre à jour|Jetzt aktualisieren
Você já possui a versão mais recente.|You already have the latest version.|Ya tiene la versión más reciente.|Vous avez déjà la dernière version.|Sie haben bereits die neueste Version.
Nova versão disponível|New version available|Nueva versión disponible|Nouvelle version disponible|Neue Version verfügbar
Consultando GitHub…|Checking GitHub…|Consultando GitHub…|Consultation de GitHub…|GitHub wird abgefragt…
Baixando atualização…|Downloading update…|Descargando actualización…|Téléchargement…|Update wird heruntergeladen…
Cancelando download…|Cancelling download…|Cancelando descarga…|Annulation…|Download wird abgebrochen…
Aguarde…|Please wait…|Espere…|Veuillez patienter…|Bitte warten…
Aguarde a operação atual terminar.|Wait for the current operation to finish.|Espere a que termine la operación.|Attendez la fin de l’opération.|Warten Sie, bis der Vorgang abgeschlossen ist.
O WinOptimus será fechado e reaberto automaticamente após a instalação. Continuar?|WinOptimus will close and reopen automatically after installation. Continue?|WinOptimus se cerrará y abrirá automáticamente. ¿Continuar?|WinOptimus sera fermé et rouvert automatiquement. Continuer ?|WinOptimus wird automatisch geschlossen und neu gestartet. Fortfahren?
""".splitlines():
    p,*v=linha.split("|"); T[p]=dict(zip(("en","es","fr","de"),v))

for linha in """Sistema e hardware|System and hardware|Sistema y hardware|Système et matériel|System und Hardware
Integridade e recuperação|Integrity and recovery|Integridad y recuperación|Intégrité et récupération|Integrität und Wiederherstellung
Segurança e eventos|Security and events|Seguridad y eventos|Sécurité et événements|Sicherheit und Ereignisse
Arquivos e armazenamento|Files and storage|Archivos y almacenamiento|Fichiers et stockage|Dateien und Speicher
Registro|Registry|Registro|Registre|Registrierung
Desempenho e reparo|Performance and repair|Rendimiento y reparación|Performances et réparation|Leistung und Reparatur
Energia|Power|Energía|Énergie|Energie
Jogos e gráficos|Gaming and graphics|Juegos y gráficos|Jeux et graphismes|Spiele und Grafik
Informações e conexões|Information and connections|Información y conexiones|Informations et connexions|Informationen und Verbindungen
Diagnóstico e ajustes|Diagnostics and settings|Diagnóstico y ajustes|Diagnostic et réglages|Diagnose und Einstellungen
Instalação e atualizações|Installation and updates|Instalación y actualizaciones|Installation et mises à jour|Installation und Updates
Aplicativos e desinstalação|Apps and uninstall|Aplicaciones y desinstalación|Applications et désinstallation|Apps und Deinstallation
Administração do Windows|Windows administration|Administración de Windows|Administration Windows|Windows-Verwaltung
Drivers e desligamento|Drivers and shutdown|Controladores y apagado|Pilotes et arrêt|Treiber und Herunterfahren
Análise e saúde|Analysis and health|Análisis y salud|Analyse et santé|Analyse und Zustand
Verificação e reparo|Check and repair|Verificación y reparación|Vérification et réparation|Prüfung und Reparatur
Capacidade de armazenamento|Storage capacity|Capacidad de almacenamiento|Capacité de stockage|Speicherkapazität
Utilitários|Utilities|Utilidades|Utilitaires|Dienstprogramme
Outras ferramentas|Other tools|Otras herramientas|Autres outils|Weitere Werkzeuge
Confirmar operação|Confirm operation|Confirmar operación|Confirmer l’opération|Vorgang bestätigen
Executar|Run|Ejecutar|Exécuter|Ausführen
Download oficial|Official download|Descarga oficial|Téléchargement officiel|Offizieller Download
Localizar executável|Locate executable|Localizar ejecutable|Localiser l’exécutable|Programmdatei suchen
Verificar novamente|Check again|Comprobar de nuevo|Vérifier de nouveau|Erneut prüfen
Ferramenta disponível|Tool available|Herramienta disponible|Outil disponible|Werkzeug verfügbar
Ferramenta não encontrada|Tool not found|Herramienta no encontrada|Outil introuvable|Werkzeug nicht gefunden
Revise a ação antes de continuar.|Review the action before continuing.|Revise la acción antes de continuar.|Vérifiez l’action avant de continuer.|Prüfen Sie den Vorgang vor dem Fortfahren.
""".splitlines():
    p,*v=linha.split("|"); T[p]=dict(zip(("en","es","fr","de"),v))


for linha in """Verificar integridade|Check Windows integrity|Verificar integridad|Vérifier l’intégrité|Integrität prüfen
Reparar Windows|Repair Windows|Reparar Windows|Réparer Windows|Windows reparieren
Reparar disco|Repair disk|Reparar disco|Réparer le disque|Datenträger reparieren
Recuperação do Windows|Windows recovery|Recuperación de Windows|Récupération Windows|Windows-Wiederherstellung
Limpeza de componentes|Component cleanup|Limpieza de componentes|Nettoyage des composants|Komponentenbereinigung
Ver detalhes completos|View full details|Ver detalles completos|Voir tous les détails|Alle Details anzeigen
Copiar seção|Copy section|Copiar sección|Copier la section|Abschnitt kopieren
Copiar tudo|Copy all|Copiar todo|Tout copier|Alles kopieren
""".splitlines():
    p,*v=linha.split("|"); T[p]=dict(zip(("en","es","fr","de"),v))

# Rótulos dos novos grupos e controles de navegação, sem alterar os idiomas existentes.
for linha in """Energia|Power|Energía|Énergie|Energie
Jogos e gráficos|Gaming and graphics|Juegos y gráficos|Jeux et graphismes|Spiele und Grafik
Reparar interface|Repair interface|Reparar interfaz|Réparer l’interface|Oberfläche reparieren
Aparência|Appearance|Apariencia|Apparence|Darstellung
Escuro|Dark|Oscuro|Sombre|Dunkel
Claro|Light|Claro|Clair|Hell
Aplicar tema|Apply theme|Aplicar tema|Appliquer le thème|Design anwenden
Central de operações|Operations center|Centro de operaciones|Centre des opérations|Aufgabenzentrale
Analisar seleção|Analyze selection|Analizar selección|Analyser la sélection|Auswahl analysieren
Revisar alterações|Review changes|Revisar cambios|Vérifier les modifications|Änderungen prüfen
Atualizar todos|Update all|Actualizar todo|Tout mettre à jour|Alle aktualisieren
Adicionar à fila|Add to queue|Añadir a la cola|Ajouter à la file|Zur Warteschlange hinzufügen
Remover da fila|Remove from queue|Quitar de la cola|Retirer de la file|Aus Warteschlange entfernen
Ver progresso|View progress|Ver progreso|Voir la progression|Fortschritt anzeigen
""".splitlines():
    p,*v=linha.split("|");T[p]=dict(zip(("en","es","fr","de"),v))

# Navegação e painel: os IDs permanecem em português, os rótulos são traduzidos.
for linha in """Manutenção|Maintenance|Mantenimiento|Maintenance|Wartung
Sistema|System|Sistema|Système|System
Reversão|Undo changes|Reversión|Annulation|Rückgängig
Automático|Automatic|Automático|Automatique|Automatisch
Meu PC|My PC|Mi PC|Mon PC|Mein PC
Bem-vindo ao WinOptimus|Welcome to WinOptimus|Bienvenido a WinOptimus|Bienvenue dans WinOptimus|Willkommen bei WinOptimus
Análise rápida do sistema|Quick system analysis|Análisis rápido del sistema|Analyse rapide du système|Schnelle Systemanalyse
Ações rápidas|Quick actions|Acciones rápidas|Actions rapides|Schnellaktionen
Categorias de ferramentas|Tool categories|Categorías de herramientas|Catégories d’outils|Werkzeugkategorien
Limpeza e registro|Cleanup and registry|Limpieza y registro|Nettoyage et registre|Bereinigung und Registry
Desempenho e inicialização|Performance and startup|Rendimiento e inicio|Performances et démarrage|Leistung und Autostart
Desempenho, inicialização e energia|Performance, startup and power|Rendimiento, inicio y energía|Performances, démarrage et énergie|Leistung, Autostart und Energie
Integridade, segurança e reparo|Integrity, security and repair|Integridad, seguridad y reparación|Intégrité, sécurité et réparation|Integrität, Sicherheit und Reparatur
Instalar, atualizar e desinstalar|Install, update and uninstall|Instalar, actualizar y desinstalar|Installer, mettre à jour et désinstaller|Installieren, aktualisieren und deinstallieren
Hardware e administração|Hardware and administration|Hardware y administración|Matériel et administration|Hardware und Verwaltung
Conexões, rotas e diagnóstico|Connections, routes and diagnostics|Conexiones, rutas y diagnóstico|Connexions, routes et diagnostic|Verbindungen, Routen und Diagnose
Espaço, saúde e discos|Space, health and disks|Espacio, salud y discos|Espace, santé et disques|Speicherplatz, Zustand und Laufwerke
Utilitários e compatibilidade|Utilities and compatibility|Utilidades y compatibilidad|Utilitaires et compatibilité|Dienstprogramme und Kompatibilität
Integridade e reparo|Integrity and repair|Integridad y reparación|Intégrité et réparation|Integrität und Reparatur
Segurança e recuperação|Security and recovery|Seguridad y recuperación|Sécurité et récupération|Sicherheit und Wiederherstellung
Catálogo e gestão|Catalog and management|Catálogo y gestión|Catalogue et gestion|Katalog und Verwaltung
Sobre o computador|About this PC|Acerca del equipo|À propos du PC|Über den PC
Administração|Administration|Administración|Administration|Verwaltung
Informações e ajustes|Information and settings|Información y ajustes|Informations et réglages|Informationen und Einstellungen
Espaço e saúde|Space and health|Espacio y salud|Espace et santé|Speicherplatz und Zustand
Compatibilidade e desligamento|Compatibility and shutdown|Compatibilidad y apagado|Compatibilité et arrêt|Kompatibilität und Herunterfahren
Dados e instalação|Data and installation|Datos e instalación|Données et installation|Daten und Installation
Otimizar Windows|Optimize Windows|Optimizar Windows|Optimiser Windows|Windows optimieren
Arquivos desnecessários|Unnecessary files|Archivos innecesarios|Fichiers inutiles|Nicht benötigte Dateien
Inicialização do Windows|Windows startup|Inicio de Windows|Démarrage de Windows|Windows-Autostart
Proteção do Windows|Windows protection|Protección de Windows|Protection Windows|Windows-Schutz
Proteção|Protection|Protección|Protection|Schutz
Analisar proteção|Analyze protection|Analizar protección|Analyser la protection|Schutz analysieren
Alterações recentes|Recent changes|Cambios recientes|Modifications récentes|Letzte Änderungen
Abrir Defender|Open Defender|Abrir Defender|Ouvrir Defender|Defender öffnen
Autorizar exclusão|Approve exclusion|Autorizar exclusión|Autoriser l’exclusion|Ausschluss genehmigen
Reativar alerta|Restore alert|Reactivar alerta|Réactiver l’alerte|Warnung reaktivieren
Abrir configuração|Open settings|Abrir configuración|Ouvrir les paramètres|Einstellungen öffnen
Espaço em disco|Disk space|Espacio en disco|Espace disque|Speicherplatz
Programas desatualizados|Outdated programs|Programas desactualizados|Programmes obsolètes|Veraltete Programme
Mais detalhes|More details|Más detalles|Plus de détails|Weitere Details
Voltar ao resumo|Back to summary|Volver al resumen|Retour au résumé|Zur Übersicht
Índice de diagnóstico|Diagnostic score|Índice de diagnóstico|Indice de diagnostic|Diagnosewert
de 100|out of 100|de 100|sur 100|von 100
OK vale 1, atenção 0,5 e falha 0. Informações e consultas inconclusivas não entram na nota.|OK counts as 1, warning as 0.5 and failure as 0. Informational and inconclusive checks are excluded.|OK vale 1, atención 0,5 y fallo 0. Se excluyen información y consultas inconclusas.|OK vaut 1, attention 0,5 et échec 0. Les informations et résultats non concluants sont exclus.|OK zählt 1, Warnung 0,5 und Fehler 0. Informationen und unklare Ergebnisse zählen nicht.
Inicie para consultar o sistema.|Start to check the system.|Inicie para consultar el sistema.|Lancez pour vérifier le système.|Starten Sie die Systemprüfung.
Falhas identificadas|Issues found|Fallos identificados|Anomalies détectées|Fehler erkannt
Requer atenção|Needs attention|Requiere atención|Attention requise|Aufmerksamkeit erforderlich
Sem alertas confirmados|No confirmed alerts|Sin alertas confirmadas|Aucune alerte confirmée|Keine bestätigten Warnungen
Sem avaliação suficiente|Not enough results|Resultados insuficientes|Résultats insuffisants|Unzureichende Ergebnisse
verificação satisfatória|satisfactory check|verificación satisfactoria|vérification satisfaisante|erfolgreiche Prüfung
verificações satisfatórias|satisfactory checks|verificaciones satisfactorias|vérifications satisfaisantes|erfolgreiche Prüfungen
recomendação de manutenção|maintenance recommendation|recomendación de mantenimiento|recommandation de maintenance|Wartungsempfehlung
recomendações de manutenção|maintenance recommendations|recomendaciones de mantenimiento|recommandations de maintenance|Wartungsempfehlungen
informativa|informational|informativa|informatif|informativ
informativas|informational|informativas|informatifs|informativ
inconclusiva|inconclusive|inconclusa|non concluant|unklar
inconclusivas|inconclusive|inconclusas|non concluants|unklar
Normal|Normal|Normal|Normal|Normal
Atenção|Attention|Atención|Attention|Achtung
Falha|Failure|Fallo|Échec|Fehler
Informativo|Informational|Informativo|Informatif|Informativ
Inconclusivo|Inconclusive|Inconcluso|Non concluant|Unklar
Revise os arquivos na ferramenta Limpeza.|Review files in Cleanup.|Revise los archivos en Limpieza.|Vérifiez les fichiers dans Nettoyage.|Dateien unter Bereinigung prüfen.
Revise os programas de inicialização, se necessário.|Review startup programs if needed.|Revise los programas de inicio si es necesario.|Vérifiez les programmes de démarrage si nécessaire.|Autostartprogramme bei Bedarf prüfen.
Confira a proteção na página Diagnóstico.|Check protection in Diagnostics.|Compruebe la protección en Diagnóstico.|Vérifiez la protection dans Diagnostic.|Schutz unter Diagnose prüfen.
Confira os dispositivos na página Sistema.|Check devices on the System page.|Compruebe los dispositivos en Sistema.|Vérifiez les périphériques dans Système.|Geräte unter System prüfen.
Consulte Saúde dos discos.|Check Disk health.|Consulte Salud de discos.|Consultez Santé des disques.|Laufwerkszustand prüfen.
Revise o espaço em Armazenamento.|Review space in Storage.|Revise el espacio en Almacenamiento.|Vérifiez l’espace dans Stockage.|Speicherplatz unter Speicher prüfen.
Revise as atualizações na página Programas.|Review updates on the Apps page.|Revise las actualizaciones en Programas.|Vérifiez les mises à jour dans Programmes.|Updates unter Programme prüfen.
Aguardando análise|Waiting for analysis|Esperando análisis|En attente d’analyse|Warte auf Analyse
Analisar novamente|Analyze again|Analizar de nuevo|Analyser à nouveau|Erneut analysieren
Última análise|Last analysis|Último análisis|Dernière analyse|Letzte Analyse
Última análise: —|Last analysis: —|Último análisis: —|Dernière analyse : —|Letzte Analyse: —
Última manutenção|Last maintenance|Último mantenimiento|Dernière maintenance|Letzte Wartung
Última manutenção: —|Last maintenance: —|Último mantenimiento: —|Dernière maintenance : —|Letzte Wartung: —
consultas com resultado|checks with results|consultas con resultado|contrôles avec résultat|Abfragen mit Ergebnis
Analisando…|Analyzing…|Analizando…|Analyse en cours…|Analyse läuft…
Aguarde a manutenção atual.|Wait for current maintenance.|Espere el mantenimiento actual.|Attendez la maintenance en cours.|Laufende Wartung abwarten.
Análise indisponível|Analysis unavailable|Análisis no disponible|Analyse indisponible|Analyse nicht verfügbar
Indisponível|Unavailable|No disponible|Indisponible|Nicht verfügbar
Não informado|Not reported|No informado|Non renseigné|Nicht gemeldet
Defender ativo|Defender active|Defender activo|Defender actif|Defender aktiv
Verificar proteção|Check protection|Verificar protección|Vérifier la protection|Schutz prüfen
Saúde não confirmada|Health not confirmed|Salud sin confirmar|État non confirmé|Zustand nicht bestätigt
Windows relatou atenção ou falha|Windows reported a warning or failure|Windows indicó alerta o fallo|Windows a signalé une alerte ou une panne|Windows meldet Warnung oder Fehler
{n} entradas registradas|{n} registered entries|{n} entradas registradas|{n} entrées enregistrées|{n} registrierte Einträge
{n} com estado diferente de OK|{n} with non-OK status|{n} con estado distinto de OK|{n} avec état différent de OK|{n} mit Status ungleich OK
{n} sem estado informado|{n} without reported status|{n} sin estado informado|{n} sans état renseigné|{n} ohne gemeldeten Status
{n} com estado OK|{n} with OK status|{n} con estado OK|{n} avec état OK|{n} mit Status OK
{n} saudáveis (Windows)|{n} healthy (Windows)|{n} saludables (Windows)|{n} sains (Windows)|{n} fehlerfrei (Windows)
{n} atualizações identificadas|{n} updates identified|{n} actualizaciones identificadas|{n} mises à jour identifiées|{n} Updates gefunden
Nenhuma atualização confirmada|No update confirmed|Ninguna actualización confirmada|Aucune mise à jour confirmée|Kein Update bestätigt
Resultado disponível nesta sessão.|Result available in this session.|Resultado disponible en esta sesión.|Résultat disponible pour cette session.|Ergebnis in dieser Sitzung verfügbar.
Atividade|Uptime|Tiempo activo|Temps de fonctionnement|Betriebszeit
Consultar histórico|View history|Consultar historial|Consulter l’historique|Verlauf ansehen
Restaure ajustes nos painéis que já oferecem reversão. Limpeza e exclusões não podem ser desfeitas aqui.|Restore settings in panels that support undo. Cleanup and deletions cannot be undone here.|Restaure ajustes en los paneles que permiten revertir. La limpieza y las eliminaciones no se pueden deshacer aquí.|Restaurez les réglages dans les panneaux qui le permettent. Le nettoyage et les suppressions ne peuvent pas être annulés ici.|Stellen Sie Einstellungen in den unterstützten Bereichen wieder her. Bereinigung und Löschungen können hier nicht rückgängig gemacht werden.
""".splitlines():
    p,*v=linha.split("|");T[p]=dict(zip(("en","es","fr","de"),v))

def tr(s):
    if IDIOMA=="pt":
        return {"Identificar arquivos bloqueados":"Desbloquear arquivos em uso", "Recuperar arquivos apagados":"Recuperar arquivos excluídos", "Vídeos e áudios":"YouTube MP3/MP4", "Políticas de grupo":"Políticas do Windows", "Verificar DISM":"Verificar imagem do Windows","Reparar DISM":"Reparar imagem do Windows","Verificar SFC":"Verificar arquivos do sistema","Reparar SFC":"Reparar arquivos do sistema","Gráficos e HAGS":"Configurações gráficas"}.get(s,s)
    prefixo=s[:len(s)-len(s.lstrip())]
    return prefixo+T.get(s.strip(),{}).get(IDIOMA,s.strip())


def salvar(codigo):
    if codigo not in IDIOMAS: return
    DATA.mkdir(exist_ok=True)
    (DATA/"idioma.txt").write_text(codigo,encoding="utf8")
