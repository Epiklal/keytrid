"""English texts. The keys are the German texts in the code."""
TEXTE = {
    # Actions
    "Standard": "Default", "Nichts": "Nothing", "Taste oder Kombination": "Key or shortcut", "Medien und Ton": "Media and sound",
    "Makro": "Macro", "Programm oder Befehl": "Program or command", "DPI höher": "DPI up", "DPI niedriger": "DPI down",
    "DPI-Shift (halten)": "DPI shift (hold)", "DPI-Stufen durchschalten": "Cycle DPI steps", "Nach links scrollen": "Scroll left",
    "Nach rechts scrollen": "Scroll right", "Akkustand anzeigen": "Show battery level", "Licht an/aus": "Lighting on/off",
    "Profil wechseln": "Switch profile", "Wiedergabe/Pause": "Play/pause", "Nächster Titel": "Next track", "Vorheriger Titel": "Previous track",
    "Ton aus": "Mute", "Lauter": "Volume up", "Leiser": "Volume down", "Mikrofon stumm": "Mute microphone", "Medien": "Media",
    "Noch keine Taste": "No key yet", "Noch kein Befehl": "No command yet", "Noch kein Makro": "No macro yet", "Nächstes Profil": "Next profile",
    "Makro {}": "Macro {}", "Profil {}": "Profile {}", "Tasten können nicht gesendet werden: {}": "Keys cannot be sent: {}",
    "Befehl startet nicht: {}": "Command does not start: {}",
    "Linksklick": "Left click", "Rechtsklick": "Right click",
    # Effects
    "Feste Farbe": "Solid color", "Verlauf": "Gradient", "Atmen": "Breathing", "Farbwechsel": "Color cycle", "Regenbogen": "Rainbow",
    "Welle": "Wave", "Taste leuchtet": "Key lights up", "Umkreis": "Radius", "Kreuz": "Cross", "Schwarze Welle": "Black wave",
    "Regenbogen mit Blitz": "Rainbow with flash", "Leuchtspur": "Light trail", "Feuer": "Fire", "Sternenhimmel": "Starry sky",
    "Tippwärme": "Typing heat", "Effekt": "Effect", "Mein Effekt": "My effect", "Mein Code": "My code", "{} (Code)": "{} (code)",
    "Der Code braucht länger als {:g} Sekunden für ein Bild. Steckt darin eine Endlosschleife?":
        "The code takes longer than {:g} seconds for one frame. Is there an endless loop in it?",
    "Der Effekt wurde unerwartet beendet.": "The effect stopped unexpectedly.", "Unbekannte Farbe: {!r}": "Unknown color: {!r}",
    "Es fehlt eine Funktion „farbe(taste, zeit, druecke)“ oder „bild(tasten, zeit, druecke)“.":
        "A function “color(key, time, presses)” or “frame(keys, time, presses)” is missing.",
    "Diese Taste gibt es nicht: {!r}": "There is no such key: {!r}", "Den Effekt „{}“ gibt es nicht mehr.": "The effect “{}” no longer exists.",
    "Aus": "Off", "Tastendruck": "Key press", "Einzelne Tasten": "Individual keys", "Hauptlicht": "Main light", "Links": "Left", "Rechts": "Right",
    "Rundum": "All around", "Zone {}": "Zone {}", "Streifen": "Strips", "DPI-Anzeige": "DPI indicator", "Tasten@Zone": "Keys",
    # Devices
    "Gerät ist aus": "Device is off", "Mausrad läuft frei ab diesem Schwung": "Mouse wheel spins freely from this speed",
    "F-Tasten ohne Fn benutzen": "Use F keys without Fn", "ungültiger Wert": "invalid value", "außerhalb des Bereichs": "out of range",
    "Hardwarefehler": "hardware error", "Gerät nicht verbunden": "device not connected", "ungültiger Feature-Index": "invalid feature index",
    "ungültige Funktion": "invalid function", "beschäftigt": "busy", "nicht unterstützt": "not supported", "Fehler {}": "Error {}",
    "Gerät antwortet nicht": "Device does not respond", "zu viele Daten für einen Bericht": "too much data for one report",
    "Verbindung geschlossen": "Connection closed", "Gerät schläft oder ist ausgeschaltet": "Device is asleep or switched off",
    "Lichtbefehle bleiben unbeantwortet": "Lighting commands are not answered",
    "{} antwortet nicht": "{} does not respond", "Gespeichert in Profil {}.": "Saved to profile {}.", "Profil {} war schon genau so.": "Profile {} was already identical.",
    # Steering wheels
    "Schaltwippe links": "Left paddle", "Schaltwippe rechts": "Right paddle", "Linker Lenkradknopf": "Left wheel button",
    "Rechter Lenkradknopf": "Right wheel button", "Schwarz oben": "Black top", "Schwarz rechts": "Black right", "Schwarz unten": "Black bottom",
    "Schwarz links": "Black left", "Rot 1 (links)": "Red 1 (left)", "Rot 2": "Red 2", "Rot 3": "Red 3", "Rot 4 (rechts)": "Red 4 (right)",
    "Steuerkreuz oben": "D-pad up", "Steuerkreuz rechts": "D-pad right", "Steuerkreuz unten": "D-pad down", "Steuerkreuz links": "D-pad left",
    "Rückwärtsgang": "Reverse", "{}. Gang": "Gear {}", "Automatik: Hebel vor": "Automatic: lever forward",
    "Automatik: Hebel zurück": "Automatic: lever back", "Für diese Einstellung fehlt noch der Zugriff": "Access for this setting is still missing",
    "Lenkrad nicht verbunden": "Steering wheel not connected", "Knopf {}": "Button {}", "Knopf ": "Button ",
    "Das Rad nimmt den Wert nicht an": "The wheel does not accept the value",
    # Device memory
    "Abtastrate {} Hz": "Polling rate {} Hz", "DPI-Stufen ": "DPI steps ", ", Start mit {}": ", starting at {}", "DPI-Shift": "DPI shift",
    "{} {} ist keine deiner Stufen, im Gerät gilt {}": "{} {} is not one of your steps, the device uses {}", "Maustaste {}": "Mouse button {}",
    "{} Tastenbelegungen": "{} assignments", "1 Tastenbelegung": "1 assignment", "Eigener Effekt": "Custom effect",
    "Licht einzelner Tasten": "Lighting of individual keys", "Licht": "Lighting", "Diesen Speicher kennt die App nicht": "The app does not know this memory layout",
    "Das Profil ist ungültig und wurde nicht geschrieben": "The profile is invalid and was not written",
    "Schreiben fehlgeschlagen, das alte Profil ist wiederhergestellt": "Writing failed, the old profile has been restored",
    "Schreiben fehlgeschlagen, das alte Profil steht vielleicht nicht mehr im Gerät. Hol es unter „Frühere Profile“ zurück.":
        "Writing failed, the old profile may no longer be on the device. Restore it under \"Earlier profiles\".",
    "Die Sicherung ließ sich nicht anlegen": "The backup could not be created",
    "Liest den Speicher …": "Reading the memory …", "Speichern": "Save", "Zurückholen": "Restore", "Frühere Profile": "Earlier profiles",
    "Vor jedem Speichern legt die App eine Sicherung an.": "The app makes a backup before every save.",
    "Was hier landet, gilt auch ohne die App und an anderen Rechnern.": "Whatever you save here also works without the app and on other computers.",
    "Profil im Gerät": "Profile in the device", "Dieses Gerät hat kein beschreibbares Profil.": "This device has no writable profile.",
    "Dieses Profil ist beschädigt oder anders aufgebaut. Die App lässt es in Ruhe.": "This profile is damaged or has a different layout. The app leaves it alone.",
    "Du hast in der App noch nichts eingestellt, das ins Gerät passt.": "You have not set anything in the app yet that fits into the device.",
    "Wird gespeichert: ": "Will be saved: ", "Nicht oder nur anders möglich: ": "Not possible, or only differently: ",
    "Steht schon genau so im Gerät.": "The device already has exactly this.", "Schreibt und prüft …": "Writing and checking …",
    "Profil {} vom {}": "Profile {} from {}",
    # Keyboard groups
    "Pfeile": "Arrows", "F-Tasten": "F keys", "Zahlen": "Numbers", "Nummernblock": "Number pad", "G-Tasten": "G keys", "Alle": "All",
    # Picking actions
    "Programm wählen": "Choose program", "Suchen": "Search", "Klicken, dann Taste drücken": "Click, then press a key",
    "Jetzt drücken …": "Press now …", "Standard ({})": "Default ({})", "Befehl, zum Beispiel: konsole": "Command, for example: konsole",
    "Leg zuerst links unter „Makros“ eines an.": "First create one under “Macros” on the left.", "Makro wählen": "Choose macro",
    # Pictures
    "Mausrad drücken": "Press wheel", "Zurück (G4)": "Back (G4)", "Vor (G5)": "Forward (G5)", "Daumentaste (G6)": "Thumb button (G6)",
    "Oben hinten (G7)": "Top rear (G7)", "Oben vorn (G8)": "Top front (G8)", "Hinter dem Rad (G9)": "Behind the wheel (G9)",
    "Rad nach rechts": "Wheel right", "Rad nach links": "Wheel left",
    "Noch kein Logitech-Gerät gefunden. Schließ eines an, es erscheint hier von selbst.":
        "No Logitech device found yet. Plug one in and it shows up here by itself.",
    # Effects page
    "Effekte selbst schreiben": "Write your own effects", "Tempo Grundlicht": "Base light speed", "Tempo beim Tippen": "Typing speed",
    "Größe": "Size", "Regenbogenfarben": "Rainbow colors", "Grundfarbe": "Base color", "Zweite Farbe": "Second color",
    "Tempo des Grundlichts": "Base light speed", "Farbe beim Tippen": "Color when typing", "In Regenbogenfarben": "In rainbow colors", "Tempo": "Speed",
    "Breite": "Width", "Grundlicht": "Base light", "Beim Tippen": "When typing", "Tempo der Welle": "Wave speed", "Verblasst schneller": "Fades faster",
    "Breite der Welle": "Wave width", "Effekte": "Effects", "Neuer Code": "New code", "Neuer Baukasten": "New effect kit",
    "Ordner öffnen": "Open folder", "Name des Effekts": "Effect name", "Als Code": "As code",
    "Legt eine Kopie als Python-Code an, die du weiterbearbeiten kannst": "Creates a copy as Python code that you can keep editing",
    "Löschen": "Delete", "Kopieren": "Copy", "Speichern und starten": "Save and start", "Strg+S": "Ctrl+S", "Hilfe": "Help",
    "Wähle links einen Effekt. Er läuft dann sofort auf deiner Tastatur.": "Pick an effect on the left. It starts on your keyboard right away.",
    "Damit Effekte auf dein Tippen reagieren, muss die App Tastendrücke lesen dürfen. Danach können das alle Programme, die du startest, aber nur bei "
    "Logitech-Tastaturen. Die App speichert nichts davon.":
        "For effects to react to your typing, the app has to be allowed to read key presses. After that, every program you start can do so, but only on "
        "Logitech keyboards. The app stores none of it.",
    "Erlauben": "Allow", "Effekt löschen": "Delete effect", "„{}“ löschen? Das lässt sich nicht rückgängig machen.": "Delete “{}”? This cannot be undone.",
    "Abbrechen": "Cancel", "Geändert, noch nicht gestartet": "Changed, not started yet", "Zeile {}: {}": "Line {}: {}", "Zeile {}: ": "Line {}: ",
    "Fehler im Code": "Error in the code", "läuft": "running", "läuft nicht": "not running", "Keine passende Tastatur": "No suitable keyboard",
    "Tastatur nicht verbunden": "Keyboard not connected", "Strg+S speichert und startet": "Ctrl+S saves and starts", "Effekt-Code": "Effect code",
    "Voll geladen": "Fully charged", "Lädt": "Charging", "lädt": "charging", "Akku": "Battery", "Farbwelt {}": "Color theme {}",
    "Farbe als Hexwert": "Color as hex value",
    # Window
    "Maus": "Mouse", "Tastatur": "Keyboard", "Lenkrad": "Steering wheel", "Gerät": "Device", "Übersicht": "Overview", "Makros": "Macros",
    "Übernehmen": "Apply", "Schickt alle Einstellungen noch einmal an die Geräte und speichert sie": "Sends all settings to the devices again and saves them",
    "Profil": "Profile", "Einstellungen": "Settings", "Öffnen": "Open", ", lädt": ", charging", "Licht einschalten": "Turn lighting on",
    "Licht ausschalten": "Turn lighting off", "Beenden": "Quit", "Noch {} % Akku.": "{} % battery left.", "{} fast leer": "{} is almost empty",
    "Effekt: ": "Effect: ", "Wird gesendet …": "Sending …", "Übernommen": "Applied", "Nicht übernommen: ": "Not applied: ",
    "Kein Gerät verbunden.": "No device connected.", ", aus": ", off",
    "{} läuft weiter": "{} is still running", "Zum Öffnen noch einmal starten. Beenden geht in den Einstellungen.": "Start it again to open it. Quit it in the settings.",
    # Macros
    "Einmal": "Once", "Solange gehalten": "While held", "An und aus": "On and off", "Ein Druck spielt das Makro einmal ab.": "One press plays the macro once.",
    "Wiederholt sich, bis du die Taste loslässt.": "Repeats until you release the key.",
    "Ein Druck startet die Wiederholung, der nächste beendet sie.": "One press starts repeating, the next one stops it.", "Aufnahme": "Recording",
    "Nimmt auf: {} Tasten": "Recording: {} keys", "Hier klicken, um aufzunehmen": "Click here to record", "Tippe und klicke in diesem Feld": "Type and click in this box",
    "Tasten und Mausklicks mit den Pausen dazwischen": "Keys and mouse clicks with the pauses in between", "Neues Makro": "New macro",
    "Name des Makros": "Macro name", "In 3 Sekunden testen": "Test in 3 seconds",
    "Wechsle in der Zeit in ein Textfeld, dort kommt das Makro an": "Switch to a text field in the meantime, that is where the macro goes",
    "Aufnahme beenden": "Stop recording", "Wie aufgenommen": "As recorded", "Immer gleich": "Always the same", "Pause davor": "Pause before",
    "Hoch": "Up", "Runter": "Down", "Entfernen": "Remove", "Abspielen": "Playback", "Pausen": "Pauses",
    "Leg links ein Makro an und nimm es auf. Danach kannst du es bei Maus oder Tastatur auf eine Taste legen, unter „Makro“. In manchen Online-Spielen sind "
    "Makros verboten.":
        "Create a macro on the left and record it. Then assign it to a mouse button or key under “Macro”. Some online games do not allow macros.",
    "Makro 1": "Macro 1", "Makro löschen": "Delete macro", "„{}“ löschen? Tasten, auf denen es liegt, tun dann nichts mehr.":
        "Delete “{}”? Keys assigned to it will then do nothing.", "Gleich geht es los …": "Starting in a moment …",
    # Device pages
    "Von der Mitte": "From the center", "Zur Mitte": "To the center", "Schritte hören": "Footsteps", "Stimmen": "Voices", "Film": "Movie",
    "Einrichten geht nicht: {}": "Setup does not work: {}", "Alles": "Everything", "Helligkeit": "Brightness", "Gerätespeicher benutzen": "Use device memory",
    "Farbe": "Color", "Richtung": "Direction", "Dein Effekt „{}“ läuft   ": "Your effect “{}” is running   ",
    "Leuchtet gerade aus dem Gerätespeicher": "Lighting currently comes from the device memory", "Im Gerät speichern": "Save to device",
    "Damit Licht, DPI und Tasten auch ohne die App gelten": "So that lighting, DPI and buttons also work without the app", "Mehr": "More",
    "Nicht verbunden": "Not connected", "Tasten über die App steuern": "Control buttons with the app", "App steuert die Tasten": "App controls the buttons",
    "Stufe hinzufügen": "Add step", "Stufen": "Steps", "Zwischen diesen Werten springen die DPI-Tasten.": "The DPI buttons switch between these values.",
    "DPI-Shift, solange die Taste gehalten wird": "DPI shift while the button is held", "Abtastrate": "Polling rate", "Empfindlichkeit": "Sensitivity",
    "Tasten": "Buttons", "Taste {}": "Button {}", "Zurück": "Back", "Vor": "Forward", "Stufe {}": "Step {}", "Stufe entfernen": "Remove step",
    "Eigene Belegung, DPI-Stufen und Abtastrate gelten, solange {} läuft.": "Custom assignments, DPI steps and polling rate apply while {} is running.",
    "Aus: Tasten, Stufen und Abtastrate kommen aus dem Speicher der Maus.": "Off: buttons, steps and polling rate come from the mouse's memory.",
    "G-Tasten über die App steuern": "Control G keys with the app", "App steuert die G-Tasten": "App controls the G keys", "der Tastatur": "of the keyboard",
    "des Headsets": "of the headset", "Die Belegung gilt, solange {} läuft.": "The assignments apply while {} is running.",
    " Mit M1, M2 und M3 wechselst du zwischen drei Belegungen.": " M1, M2 and M3 switch between three sets.",
    "Aus: Die G-Tasten machen, was im Speicher {} steht.": "Off: the G keys do what is stored in the memory {}.",
    "Feststelltaste": "Caps Lock", "Menü": "Menu", "Alt links": "Left Alt", "Helligkeit der Tastatur": "Keyboard brightness",
    "Farbe wählen, dann oben über Tasten ziehen oder eine Gruppe färben:": "Pick a color, then drag across the keys above or color a group:",
    "Spielmodus": "Game mode", "Einstellbar, wenn die App Licht oder G-Tasten steuert.": "Adjustable while the app controls the lighting or the G keys.",
    "Störende Tasten beim Spielen sperren": "Block keys that get in the way while gaming", "Effekte & Code": "Effects & code",
    "Das Headset ist aus. Schalte es ein, dann erscheint es hier von selbst.": "The headset is off. Switch it on and it shows up here by itself.",
    "Nebenton": "Sidetone", "Nie": "Never", "1 Std": "1 h", "Wie laut du dich selbst über das Mikrofon hörst.": "How loudly you hear yourself through the microphone.",
    "Automatisch ausschalten": "Switch off automatically", "Klang": "Sound",
    "Dieses Gerät zeigt nur seinen Akkustand, einstellen lässt sich hier nichts.": "This device only shows its battery level, there is nothing to adjust here.",
    "Kupplung": "Clutch", "Bremse": "Brake", "Gas": "Throttle", "Drück einen Knopf am Lenkrad, um ihn zu testen.": "Press a button on the wheel to test it.",
    "Lenkwinkel in Grad": "Steering range in degrees", "Lenkwinkel": "Steering range", "Kraft": "Force", "Zentrierung": "Centering",
    "Gas und Bremse als eine Achse": "Throttle and brake as one axis", "Zum Ändern fehlt noch der Zugriff": "Access is needed to change this",
    "Linux erlaubt das zuerst nur dem Administrator. Einmal einrichten genügt, dafür fragt dein System nach deinem Passwort.":
        "At first Linux only allows the administrator to do this. Setting it up once is enough, your system will ask for your password.",
    "Zugriff einrichten": "Set up access",
    "Wie weit du das Rad von ganz links bis ganz rechts drehst. Tipp jeden Wert ein, zum Beispiel 280. Er gehört zum Profil, jedes Spiel kann also seinen "
    "eigenen haben.":
        "How far the wheel turns from full left to full right. Type any value, for example 280. It belongs to the profile, so every game can have its own.",
    "Zurücksetzen": "Reset", "Mitte": "Center", "Hier ist die Mitte": "This is the center", "{} verschoben": "shifted by {}",
    "Die Rückstellung zieht weiter zu der Mitte, die sich das Rad selbst gemerkt hat. Steck das Lenkrad kurz aus und wieder ein, dann sucht es sie neu.":
        "The return force still pulls to the center the wheel has stored itself. Unplug the wheel briefly and plug it back in, then it looks for the center again.",
    "Steht das Rad gerade, aber die Anzeige links nicht auf 0°? Halt es gerade und klick hier. Das gilt, bis du das Rad aussteckst. Ein laufendes Spiel "
    "musst du neu starten.":
        "Is the wheel straight, but the display on the left not at 0°? Hold it straight and click here. This applies until you unplug the wheel. A game that is "
        "already running has to be restarted.",
    "Das Rad steht zu weit von der Mitte weg. Halt es gerade und versuch es noch einmal.": "The wheel is too far from the center. Hold it straight and try again.",
    "Mit der Maus drehen": "Turn with the mouse", "Stärke des Motors": "Motor strength", "Zieh am Rad im Bild": "Drag the wheel in the picture",
    "Zum Testen: Fass das Rad links im Bild an und zieh, dann dreht der Motor das echte Rad mit. Nimm vorher die Hände weg und halt Kabel fern. Loslassen "
    "stoppt den Motor.":
        "For testing: grab the wheel in the picture on the left and drag, the motor then turns the real wheel along. Take your hands off first and keep cables "
        "away. Letting go stops the motor.",
    "Das Rad wurde zu schnell": "The wheel got too fast", "Etwas hält das Rad fest": "Something is holding the wheel",
    "Das Rad dreht in die falsche Richtung": "The wheel turns in the wrong direction", "Der Motor antwortet nicht: {}": "The motor does not respond: {}",
    "Rückstellung zur Mitte": "Return to center", "Zieht das Rad auch ohne Spiel in die Mitte. Die meisten Spiele machen das selbst.":
        "Pulls the wheel to the center even without a game. Most games do this themselves.",
    "Feder": "Spring", "Wie stark Spiele das Rad zur Mitte ziehen dürfen.": "How strongly games may pull the wheel to the center.", "Dämpfung": "Damping",
    "Bremst schnelle Bewegungen, das Rad fühlt sich schwerer an.": "Slows down fast movements, the wheel feels heavier.", "Reibung": "Friction",
    "Gleichmäßiger Widerstand beim Drehen.": "Constant resistance while turning.",
    "Gas und Bremse als eine Achse, für sehr alte Spiele": "Throttle and brake as one axis, for very old games",
    "Der Treiber bietet für dieses Lenkrad keine Einstellungen an. Die Anzeige links funktioniert trotzdem.":
        "The driver offers no settings for this wheel. The display on the left still works.",
    "Treiber": "Driver", "Treiber: {}": "Driver: {}",
    "Linux hat für dieses Lenkrad keinen passenden Treiber geladen.": "Linux has not loaded a suitable driver for this wheel.",
    "new-lg4ff unterstützt es.": "new-lg4ff supports it.", "new-lg4ff auf GitHub ansehen": "View new-lg4ff on GitHub",
    "Regler für Feder, Dämpfung und Reibung gibt es nur mit dem Treiber new-lg4ff.": "Spring, damping and friction can only be set with the new-lg4ff driver.",
    "Regler für Feder und Dämpfung gibt es nur mit dem Treiber new-lg4ff.": "Spring and damping can only be set with the new-lg4ff driver.",
    "Regler für Feder, Dämpfung und Reibung gibt es für dieses Lenkrad nicht, new-lg4ff unterstützt es nicht.":
        "Spring, damping and friction cannot be set for this wheel, new-lg4ff does not support it.",
    "Rückwärtsgang-Hilfe": "Reverse gear helper", "1. und 2. Gang": "Gears 1 and 2", "Vor schaltet hoch": "Forward shifts up", "Zurück schaltet hoch": "Back shifts up",
    "Für ausgeleierte Schaltungen: Hebel kurz nach unten drücken, dann in den 6. Gang ziehen. Das zählt auch dann als Rückwärtsgang, wenn der Kontakt "
    "unterwegs abreißt.":
        "For worn shifters: briefly push the lever down, then pull it into 6th gear. This counts as reverse even if the contact drops out on the way.",
    "In Automatik meldet der Hebel": "In automatic, the lever sends", "„Hoch“ und „runter“ wirken im Spiel wie die Schaltwippen.":
        "In games, shifting up and down works like the paddles.",
    "Die Nummern sind die, die Spiele anzeigen. Manche Spiele zählen ab 0, dann ist es eine weniger. Standard heißt: Nur das Spiel bekommt den Knopf. Eine "
    "Belegung kommt zusätzlich dazu.":
        "The numbers are the ones games show. Some games count from 0, then it is one less. Default means only the game gets the button. An assignment is "
        "added on top.",
    "Leerlauf": "Neutral", " eingelegt": " engaged", " gedrückt": " pressed", "{} losgelassen": "{} released", "Umschalter steht auf ": "Selector is set to ",
    "Automatik": "automatic", "Gänge": "gears", ", Hebel gedrückt": ", lever pushed down", ", Rückwärtsgang bereit": ", reverse ready", "{}  (Nr. {})": "{}  (no. {})",
    # Overview and settings
    "Alle Geräte zusammen beleuchten": "Light all devices together", "Deine Geräte sind da, aber noch gesperrt": "Your devices are there, but still locked",
    "Linux lässt zuerst nur den Administrator an sie heran. Einmal einrichten genügt, dafür fragt dein System nach deinem Passwort.":
        "At first Linux only lets the administrator access them. Setting it up once is enough, your system will ask for your password.",
    "Ausgeschaltet": "Switched off", "Akku voll": "Battery full", "Akku {} %": "Battery {} %", "Eigene": "Custom", "Dunkel": "Dark", "Hell": "Light",
    "Farbton des Hintergrunds": "Background tint", "Vom System": "From the system", "Akzentfarbe": "Accent color", "Schwarz": "Black", "Grau": "Gray",
    "Nachtblau": "Night blue", "Wald": "Forest", "Beim Anmelden starten": "Start at login", "Im Hintergrund weiterlaufen": "Keep running in the background",
    "Startet unsichtbar und stellt dein Profil auf allen Geräten ein.": "Starts hidden and applies your profile to all devices.",
    "Beim Schließen des Fensters bleibt die App an. Eigene Tasten, Effekte und Profile für Spiele brauchen das.":
        "Closing the window leaves the app running. Custom keys, effects and game profiles need this.",
    "Aussehen": "Appearance", "Profile": "Profiles",
    "Ein Profil merkt sich Licht, Tasten, DPI und Klang aller Geräte. Mit einem Spiel verknüpft, geht es beim Start von selbst an und danach wieder aus.":
        "A profile remembers lighting, buttons, DPI and sound of all devices. Linked to a game, it switches on when the game starts and off again afterwards.",
    "Neues Profil": "New profile", "Geräte": "Devices", "Zusammen mit Solaar und Piper": "Together with Solaar and Piper",
    "Solaar schreibt beim Aufwachen eines Geräts eigene Werte. {} merkt das und stellt dein Profil wieder her. Piper ändert den Speicher im Gerät, der gilt "
    "nur, wenn {} nicht steuert.":
        "Solaar writes its own values when a device wakes up. {} notices and restores your profile. Piper changes the memory in the device, which only applies "
        "while {} is not in control.",
    "{} beenden": "Quit {}", "„{}“ lässt sich von außen nicht erkennen.": "“{}” cannot be detected from outside.", "Profil umbenennen": "Rename profile",
    "Profil löschen": "Delete profile", "Umbenennen": "Rename", "Geht an mit": "Switches on with", "Verknüpfung entfernen": "Remove link",
    "Spiel hinzufügen": "Add game", "aktiv": "active", "verbunden": "connected", "nicht verbunden": "not connected", "Vergessen": "Forget",
    "Diagnosebericht kopieren": "Copy diagnostic report", "Fragt die Geräte ab …": "Asking the devices …", "Kopiert": "Copied",
    "Problem auf GitHub melden": "Report a problem on GitHub", "Der Diagnosebericht ließ sich nicht erstellen.": "The diagnostic report could not be created.",
    "Ein Gerät fehlt oder macht nicht, was es soll? Der Diagnosebericht nennt Modell, USB-Kennung, HID++-Funktionen und Treiber deiner Logitech-Geräte, "
    "aber keine Seriennummern. Kopier ihn und füg ihn auf GitHub in deine Meldung ein.":
        "Is a device missing or not doing what it should? The diagnostic report lists model, USB ID, HID++ features and driver of your Logitech devices, but no "
        "serial numbers. Copy it and paste it into your issue on GitHub.",
    "Angeschlossen, aber nicht einstellbar: ": "Connected, but not adjustable: ", "Sprache": "Language", "Neu starten": "Restart",
    "nach {} ms": "after {} ms", "In {} speichern": "Save to {}", "Version {}": "Version {}",
    "Die neue Sprache gilt nach einem Neustart der App.": "The new language applies after restarting the app.",
    # Windows
    "Win rechts": "Right Win", "Befehl, zum Beispiel: notepad": "Command, for example: notepad",
    "Die Software von Logitech läuft noch": "Logitech's software is still running",
    "G HUB und {} stellen dieselben Geräte ein und überschreiben sich gegenseitig. Beende G HUB über sein Symbol neben der Uhr und schalte dort auch den "
    "Autostart aus.":
        "G HUB and {} set up the same devices and overwrite each other. Quit G HUB from its icon next to the clock and turn off its autostart there too.",
    "Zusammen mit G HUB": "Together with G HUB",
    "G HUB und {} stellen dieselben Geräte ein, deshalb sollte nur eines davon laufen. Für Force Feedback in Spielen kann der Lenkrad-Treiber von Logitech "
    "installiert bleiben.":
        "G HUB and {} set up the same devices, so only one of them should run. Logitech's wheel driver can stay installed for force feedback in games.",
    "Kraft in Spielen": "Force in games",
    "Damit Spiele das Rad bewegen können, brauchen sie unter Windows den Treiber von Logitech. Hier ist für dieses Rad keiner eingerichtet. Lenkwinkel, "
    "Rückstellung und Tasten gehen auch ohne ihn.":
        "To move the wheel, games on Windows need Logitech's driver. None is set up for this wheel here. Steering range, centering and buttons work "
        "without it.",
    "Die Sicherung für den Motor startet nicht": "The safety process for the motor does not start",
}

# Labels on the drawn keyboard for the US layout, by light code
BESCHRIFTUNG = {
    50: "`", 42: "-", 43: "=", 25: "Y", 44: "[", 45: "]", 48: ";", 49: "'", 47: "\\", 97: "\\", 26: "Z", 53: "/", 67: "PrtSc", 68: "ScrLk", 70: "Ins",
    71: "Home", 72: "PgUp", 73: "Del", 74: "End", 75: "PgDn", 104: "Ctrl", 108: "Ctrl", 110: "Alt", 98: "Menu", 96: ".",
}
# Key names in effect code
TASTENNAMEN = {
    39: "BACKSPACE", 41: "SPACE", 54: "CAPS LOCK", 105: "SHIFT", 109: "RIGHT SHIFT", 104: "CTRL", 108: "RIGHT CTRL", 106: "ALT", 110: "RIGHT ALT", 107: "SUPER",
    76: "RIGHT", 77: "LEFT", 78: "DOWN", 79: "UP", 67: "PRINT", 68: "SCROLL LOCK", 69: "PAUSE", 70: "INSERT", 71: "HOME", 72: "PAGE UP", 73: "DELETE",
    74: "END", 75: "PAGE DOWN", 98: "MENU", 96: "NUM .", 97: "ISO", 153: "BRIGHTNESS", 158: "PREVIOUS", 155: "PLAY", 157: "NEXT", 156: "MUTE",
}
# evdev names, everything else reads fine as it is
EVDEV_NAMEN = {
    "KEY_LEFTCTRL": "Ctrl", "KEY_RIGHTCTRL": "Right Ctrl", "KEY_LEFTSHIFT": "Shift", "KEY_RIGHTSHIFT": "Right Shift", "KEY_LEFTALT": "Alt",
    "KEY_RIGHTALT": "Right Alt", "KEY_LEFTMETA": "Super", "KEY_RIGHTMETA": "Right Super", "KEY_SEMICOLON": ";", "KEY_APOSTROPHE": "'", "KEY_LEFTBRACE": "[",
    "KEY_RIGHTBRACE": "]", "KEY_MINUS": "-", "KEY_EQUAL": "=", "KEY_GRAVE": "`", "KEY_BACKSLASH": "\\", "KEY_102ND": "ISO \\", "KEY_COMMA": ",",
    "KEY_DOT": ".", "KEY_SLASH": "/", "KEY_PAGEUP": "Page Up", "KEY_PAGEDOWN": "Page Down", "KEY_CAPSLOCK": "Caps Lock", "KEY_SYSRQ": "Print",
    "KEY_COMPOSE": "Menu", "KEY_SCROLLLOCK": "Scroll Lock", "BTN_LEFT": "Left click", "BTN_RIGHT": "Right click", "BTN_MIDDLE": "Middle click",
    "BTN_SIDE": "Mouse back", "BTN_EXTRA": "Mouse forward",
}

# Effect code: first whole comments, then single words. Both languages keep working.
KOMMENTARE = {
    '"""Mein Effekt"""': '"""My effect"""', "# so weit ist die Welle schon gelaufen": "# how far the wave has travelled",
    '"""Flammen von unten, beim Tippen lodert es auf"""': '"""Flames from below, typing makes them flare up"""',
    "# Langsam angleichen, sonst zappelt es": "# Follow slowly, otherwise it jitters",
    '"""Funkelnde Sterne, jeder Tastendruck setzt einen neuen"""': '"""Twinkling stars, every key press adds a new one"""',
    '"""Je öfter du eine Taste drückst, desto heißer wird sie"""': '"""The more often you press a key, the hotter it gets"""',
    "# kühlt langsam ab": "# cools down slowly", '"""Grüner Regen in den Spalten"""': '"""Green rain in the columns"""',
    "# Sekunden pro Durchlauf": "# seconds per cycle", "# Tasten pro Sekunde": "# keys per second", "# Breite des Rings in Tasten": "# width of the ring in keys",
    "# schon über den Rand gelaufen": "# already past the edge", "# Sekunden bis zum Verblassen": "# seconds until it fades",
    "# Tasten in jede Richtung": "# keys in every direction", "# Tasten rundherum": "# keys around it",
}
WOERTER = {
    "farbe": "color", "bild": "frame", "taste": "key", "tasten": "keys", "zeit": "time", "druecke": "presses", "ergebnis": "result", "mischen": "mix",
    "dunkler": "darker", "regenbogen": "rainbow", "abstand": "distance", "alter": "age", "gehalten": "held", "beginn": "start", "helligkeit": "brightness",
    "staerke": "strength", "naehe": "closeness", "farben": "colors", "hitze": "heat", "flackern": "flicker", "ziel": "target", "sterne": "stars",
    "waerme": "warmth", "gesehen": "seen", "spalte": "column", "tempo": "speed", "kopf": "head", "GRUND": "BASE", "ZWEITE": "SECOND", "TAKT": "PERIOD",
    "TIPPEN": "TYPING", "TEMPO": "SPEED", "BREITE": "WIDTH", "DAUER": "DURATION", "LAENGE": "LENGTH", "UMKREIS": "RADIUS", "WELLE": "WAVE", "NACHT": "NIGHT",
    "rot": "red", "weiß": "white", "grün": "green", "schwarz": "black",
}

HILFE = '''<style>code { color: #79c0ff; } h3 { margin-bottom: 4px; } td { padding: 2px 14px 2px 0; }</style>
<p>An effect is a Python function. It is called up to 30 times per second for every key and returns its color:</p>
<pre>def color(key, time, presses):
    return "red"</pre>
<h3>What the function gets</h3>
<table>
<tr><td><code>key.x</code>, <code>key.y</code></td><td>Position in key widths. Esc is at 0.5 / 0.5, the number pad starts at 19</td></tr>
<tr><td><code>key.name</code></td><td>For example "A", "F5", "SPACE", "NUM 7", "G1", "LOGO"</td></tr>
<tr><td><code>key.distance(p)</code></td><td>Distance to a key press or another key</td></tr>
<tr><td><code>time</code></td><td>Seconds since the start</td></tr>
<tr><td><code>presses</code></td><td>Key presses of the last 4 seconds, each with <code>.name</code>, <code>.x</code>, <code>.y</code>,
<code>.age</code> (seconds) and <code>.held</code></td></tr>
</table>
<h3>Colors</h3>
<table>
<tr><td><code>"red"</code>, <code>"#ff8800"</code>, <code>(255, 136, 0)</code></td><td>All three forms work</td></tr>
<tr><td><code>mix(a, b, 0.5)</code></td><td>0 is color a, 1 is color b</td></tr>
<tr><td><code>darker(color, 0.3)</code></td><td>30 % brightness</td></tr>
<tr><td><code>rainbow(0.6)</code></td><td>Color wheel from 0 to 1</td></tr>
</table>
<h3>Everything at once</h3>
<p>If keys influence each other, use this function instead of <code>color</code>:</p>
<pre>def frame(keys, time, presses):
    return {k: "blue" for k in keys}</pre>
<p>Whatever you <code>print()</code> appears below the code. <code>random</code>, <code>math</code>, <code>sin</code>, <code>cos</code> and
<code>pi</code> are already there, other modules can be loaded with <code>import</code>.</p>
<p>The code runs with your user rights. Only paste code you trust.</p>'''
