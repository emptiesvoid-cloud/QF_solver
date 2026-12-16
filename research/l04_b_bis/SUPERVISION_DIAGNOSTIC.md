# Diagnostic du Job Object Windows

Le reçu de résolution L04-B indique 3,6117431 s, 174 993 408 octets de commit de pointe et un pic de trois pour une limite annoncée de deux. Le reçu de relecture indique aussi trois. Les deux reçus indiquent zéro membre actif du Job au retour. Le ZIP original les conserve sans réécriture.

Le compteur de l’adaptateur vient de `QueryInformationJobObject(JobObjectBasicAccountingInformation).ActiveProcesses`. Il ne compte ni l’arbre de processus hôte ni les processus cumulés. Le Job a été interrogé avec la structure `JobObjectExtendedLimitInformation` dans les nouvelles sondes. Le drapeau de limite active est présent et sa valeur relue vaut 2. `TotalProcesses` est cumulatif. Un PID encore comptabilisé peut déjà avoir son handle signalé. Windows documente également qu’une tentative d’association rejetée peut modifier temporairement les compteurs. [Comptabilité Microsoft](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_accounting_information) · [Limites Microsoft](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information)

| Sonde sans calcul global | Pic de comptabilité | Observation de l’appartenance et de l’état |
| --- | ---: | --- |
| Python de base sous l’adaptateur | 2 | Interpréteur et `conhost.exe` |
| Python du venv sous l’adaptateur | 3 | Lanceur du venv, interpréteur de base et `conhost.exe` dans le même Job |
| Python de base détaché, sonde seulement | 1 | Interpréteur seul |
| Python du venv détaché, sonde seulement | 3 | Le changement de drapeau sur le seul lanceur ne retire pas `conhost.exe` |
| `pythonw.exe` du venv sous l’adaptateur | 2 | Deux Python, aucun `conhost.exe` observé |
| Rejeu à déplacements imposés avec le lanceur console | 3 | `IsProcessInJob` positif pour les trois, handles non signalés au même sondage, zéro terminaison pour limite |
| Rejeu de la wheel candidate avec `pythonw.exe` | 2 | Résultat et exports identiques au rejeu console, zéro processus résiduel |

Le superviseur externe est contrôlé séparément avec `IsProcessInJob` et reste hors du Job de son enfant. En cours de terminaison, la sonde a aussi vu un compte de trois avec deux handles signalés, puis zéro membre actif et trois processus cumulés. Une tentative contrôlée d’attacher un processus synthétique créé suspendu a été refusée avec le code 1816. Le processus synthétique n’a jamais été repris. Le reçu historique ne contient ni PID ni instantané de membres. La reproduction hors résolution établit un mécanisme observé sur le même lanceur et adaptateur. L’identité des trois PID historiques demeure indéterminée.

Le défaut du reçu actuel est de ne pas distinguer la comptabilité du Job, ses membres effectivement encore vivants et la présence de l’hôte de console. Le lancement console d’un venv permet ici d’observer trois membres réellement vivants malgré le paramètre de deux. La cause observée au niveau des processus est le `conhost.exe` associé à la chaîne du lanceur Python console. La règle interne Windows qui l’admet malgré la limite n’a pas été établie.

## Correctif distinct proposé

Pour les travailleurs Python non interactifs qui redirigent explicitement leurs flux, valider l’emploi de `pythonw.exe` du venv sur les environnements cibles. Lire la limite appliquée depuis le Job et publier les pics de comptabilité et de membres confirmés vivants, les compteurs cumulés et de violations, ainsi que l’état terminal. Si le contrat impose un plafond sur les membres vivants, arrêter et consigner un dépassement confirmé. Tester séparément les flux, exceptions, codes de sortie, refus d’un processus supplémentaire et le nettoyage du Job. La limite reste à deux dans la sonde et la reproduction. L’adaptateur produit et les qualifications sont intacts. [Trace brute des sondes](evidence/WINDOWS_JOB_TRACE.json)
