BUILTIN_TOOL_DEFINITIONS = {
    "Maya": {
        "Windows": [r"C:\Program Files\Autodesk\Maya*\bin\maya.exe"],
        "Darwin": ["/Applications/Autodesk/maya*/Maya.app"],
        "Linux": ["/usr/autodesk/maya*/bin/maya"],
        "which": ["maya"],
    },
    "3ds Max": {
        "Windows": [r"C:\Program Files\Autodesk\3ds Max *\3dsmax.exe"],
        "Darwin": [],
        "Linux": [],
        "which": ["3dsmax"],
    },
    "Blender": {
        "Windows": [
            r"C:\Program Files\Blender Foundation\Blender *\blender.exe",
            r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
        ],
        "Darwin": ["/Applications/Blender.app", "/Applications/Blender*.app"],
        "Linux": ["/usr/bin/blender", "/usr/local/blender*/blender", "/snap/bin/blender"],
        "which": ["blender"],
    },
    "Houdini": {
        "Windows": [r"C:\Program Files\Side Effects Software\Houdini *\bin\houdinifx.exe"],
        "Darwin": ["/Applications/Houdini/Houdini*/Houdini*.app", "/Applications/Houdini*/Houdini*.app"],
        "Linux": ["/opt/hfs*/bin/houdinifx"],
        "which": ["houdinifx", "houdini"],
    },
    "ZBrush": {
        "Windows": [
            r"C:\Program Files\Maxon ZBrush *\ZBrush.exe",
            r"C:\Program Files\Pixologic\ZBrush *\ZBrush.exe",
        ],
        "Darwin": ["/Applications/Maxon ZBrush */ZBrush.app", "/Applications/ZBrushOSX */ZBrush.app"],
        "Linux": [],
        "which": [],
    },
    "Photoshop": {
        "Windows": [r"C:\Program Files\Adobe\Adobe Photoshop *\Photoshop.exe"],
        "Darwin": ["/Applications/Adobe Photoshop */Adobe Photoshop *.app"],
        "Linux": [],
        "which": [],
    },
    "Premiere": {
        "Windows": [r"C:\Program Files\Adobe\Adobe Premiere Pro *\Adobe Premiere Pro.exe"],
        "Darwin": ["/Applications/Adobe Premiere Pro */Adobe Premiere Pro *.app"],
        "Linux": [],
        "which": [],
    },
    "Substance 3D Painter": {
        "Windows": [
            r"C:\Program Files\Adobe\Adobe Substance 3D Painter\Adobe Substance 3D Painter.exe",
            r"C:\Program Files (x86)\Steam\steamapps\common\Substance 3D Painter *\Adobe Substance 3D Painter.exe",
        ],
        "Darwin": ["/Applications/Adobe Substance 3D Painter.app", "/Applications/Adobe Substance 3D Painter/Adobe Substance 3D Painter.app"],
        "Linux": ["/opt/Adobe/Adobe_Substance_3D_Painter/Adobe Substance 3D Painter"],
        "which": [],
    },
    "Unreal Engine": {
        "Windows": [
            r"C:\Program Files\Epic Games\UE_*\Engine\Binaries\Win64\UnrealEditor.exe",
            r"C:\Program Files\Epic Games\UE_*\Engine\Binaries\Win64\UE4Editor.exe",
        ],
        "Darwin": [
            "/Users/Shared/Epic Games/UE_*/Engine/Binaries/Mac/UnrealEditor.app",
            "/Users/Shared/Epic Games/UE_*/Engine/Binaries/Mac/UE4Editor.app",
        ],
        "Linux": ["/opt/UnrealEngine/Engine/Binaries/Linux/UnrealEditor"],
        "which": ["UnrealEditor"],
    },
    "Unity": {
        "Windows": [r"C:\Program Files\Unity\Hub\Editor\*\Editor\Unity.exe"],
        "Darwin": ["/Applications/Unity/Hub/Editor/*/Unity.app"],
        "Linux": ["~/Unity/Hub/Editor/*/Editor/Unity"],
        "which": [],
    },
    "After Effects": {
        "Windows": [r"C:\Program Files\Adobe\Adobe After Effects *\Support Files\AfterFX.exe"],
        "Darwin": ["/Applications/Adobe After Effects */Adobe After Effects *.app"],
        "Linux": [],
        "which": [],
    },
    "Arnold": {
        "Windows": [
            r"C:\Program Files\Autodesk\Arnold\maya*\bin\kick.exe",
            r"C:\Program Files\Autodesk\Arnold\3dsmax*\bin\kick.exe",
            r"C:\solidangle\mtoadeploy\*\bin\kick.exe",
        ],
        "Darwin": ["/Applications/Autodesk/Arnold/mtoa/*/bin/kick"],
        "Linux": ["/usr/autodesk/arnold/maya*/bin/kick"],
        "which": ["kick"],
    },
    "KeyShot": {
        "Windows": [
            r"C:\Program Files\KeyShot*\bin\keyshot.exe",
            r"~\AppData\Local\KeyShot*\bin\keyshot.exe",
        ],
        "Darwin": ["/Applications/KeyShot*.app"],
        "Linux": [],
        "which": ["keyshot"],
    },
    "Mari": {
        "Windows": [r"C:\Program Files\Mari*\Bundle\bin\Mari*.exe"],
        "Darwin": ["/Applications/Mari*/Mari*.app"],
        "Linux": ["/usr/local/Mari*/mari"],
        "which": ["mari"],
    },
    "Marvelous Designer": {
        "Windows": [
            r"C:\Program Files\Marvelous Designer*\MarvelousDesigner*.exe",
            r"C:\Program Files (x86)\Steam\steamapps\common\Marvelous Designer*\MarvelousDesigner*.exe",
        ],
        "Darwin": ["/Applications/MarvelousDesigner*.app"],
        "Linux": [],
        "which": [],
    },
    "Nuke": {
        "Windows": [r"C:\Program Files\Nuke*\Nuke*.exe"],
        "Darwin": ["/Applications/Nuke*/Nuke*.app"],
        "Linux": ["/usr/local/Nuke*/Nuke*"],
        "which": ["nuke"],
    },
    "Redshift": {
        "Windows": [
            r"C:\ProgramData\Redshift\bin\redshiftCmdLine.exe",
            r"C:\ProgramData\redshift\bin\redshiftCmdLine.exe",
        ],
        "Darwin": ["/Applications/redshift/bin/redshiftCmdLine"],
        "Linux": ["/usr/redshift/bin/redshiftCmdLine"],
        "which": ["redshiftCmdLine"],
    },
    "Substance 3D Designer": {
        "Windows": [
            r"C:\Program Files\Adobe\Adobe Substance 3D Designer\Adobe Substance 3D Designer.exe",
            r"C:\Program Files (x86)\Steam\steamapps\common\Substance 3D Designer *\Adobe Substance 3D Designer.exe",
        ],
        "Darwin": ["/Applications/Adobe Substance 3D Designer.app", "/Applications/Adobe Substance 3D Designer/Adobe Substance 3D Designer.app"],
        "Linux": ["/opt/Adobe/Adobe_Substance_3D_Designer/Adobe Substance 3D Designer"],
        "which": [],
    },
    "V-Ray": {
        "Windows": [
            r"C:\Program Files\Chaos Group\V-Ray\*\bin\vray.exe",
            r"C:\Program Files\Chaos\V-Ray\*\bin\vray.exe",
        ],
        "Darwin": ["/Applications/ChaosGroup/V-Ray/*/bin/vray.bin"],
        "Linux": ["/usr/ChaosGroup/V-Ray/*/bin/vray.bin"],
        "which": ["vray"],
    },
    "CINEMA 4D": {
        "Windows": [r"C:\Program Files\Maxon Cinema 4D *\Cinema 4D.exe"],
        "Darwin": ["/Applications/Maxon Cinema 4D */Cinema 4D.app"],
        "Linux": [],
        "which": [],
    },
    "KATANA": {
        "Windows": [r"C:\Program Files\Katana*\bin\katanaBin.exe"],
        "Darwin": [],
        "Linux": ["/opt/Foundry/Katana*/katana", "/usr/local/Katana*/katana"],
        "which": ["katana"],
    },
    "CLIP STUDIO PAINT": {
        "Windows": [r"C:\Program Files\CELSYS\CLIP STUDIO 1.5\CLIP STUDIO PAINT\CLIPStudioPaint.exe"],
        "Darwin": ["/Applications/CLIP STUDIO 1.5/App/CLIP STUDIO PAINT.app"],
        "Linux": [],
        "which": [],
    },
    "Illustrator": {
        "Windows": [r"C:\Program Files\Adobe\Adobe Illustrator *\Support Files\Contents\Windows\Illustrator.exe"],
        "Darwin": ["/Applications/Adobe Illustrator */Adobe Illustrator *.app"],
        "Linux": [],
        "which": [],
    },
    "DaVinci Resolve": {
        "Windows": [r"C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe"],
        "Darwin": ["/Applications/DaVinci Resolve/DaVinci Resolve.app"],
        "Linux": ["/opt/resolve/bin/resolve"],
        "which": ["resolve"],
    },

    # ---- 2D animation / drawing ----
    "Toon Boom Harmony": {
        "Windows": [r"C:\Program Files (x86)\Toon Boom Animation\Toon Boom Harmony * Premium\win64\bin\HarmonyPremium.exe"],
        "Darwin": ["/Applications/Toon Boom Harmony * Premium/Harmony Premium.app"],
        "Linux": ["/usr/local/ToonBoomAnimation/harmonyPremium_*/lnx86_64/bin/HarmonyPremium"],
        "which": ["HarmonyPremium"],
    },
    "Storyboard Pro": {
        "Windows": [r"C:\Program Files (x86)\Toon Boom Animation\Toon Boom Storyboard Pro *\win64\bin\StoryboardPro.exe"],
        "Darwin": ["/Applications/Toon Boom Storyboard Pro */Storyboard Pro *.app"],
        "Linux": [],
        "which": [],
    },
    "TVPaint": {
        "Windows": [r"C:\Program Files\TVPaint Developpement\TVPaint Animation *\TVPaint Animation*.exe"],
        "Darwin": ["/Applications/TVPaint Animation*.app"],
        "Linux": [],
        "which": [],
    },
    "OpenToonz": {
        "Windows": [r"C:\Program Files\OpenToonz\bin\OpenToonz.exe"],
        "Darwin": ["/Applications/OpenToonz.app"],
        "Linux": ["/usr/bin/opentoonz"],
        "which": ["opentoonz"],
    },
    "Moho": {
        "Windows": [r"C:\Program Files\Lost Marble\Moho *\Moho.exe"],
        "Darwin": ["/Applications/Moho*.app"],
        "Linux": [],
        "which": [],
    },
    "Live2D Cubism": {
        "Windows": [r"C:\Program Files\Live2D Cubism *\CubismEditor*.exe"],
        "Darwin": ["/Applications/Live2D Cubism */Live2D Cubism Editor *.app"],
        "Linux": [],
        "which": [],
    },
    "Krita": {
        "Windows": [r"C:\Program Files\Krita (x64)\bin\krita.exe"],
        "Darwin": ["/Applications/krita.app"],
        "Linux": ["/usr/bin/krita"],
        "which": ["krita"],
    },
    "GIMP": {
        "Windows": [r"C:\Program Files\GIMP *\bin\gimp-[0-9]*.exe"],
        "Darwin": ["/Applications/GIMP*.app"],
        "Linux": ["/usr/bin/gimp"],
        "which": ["gimp"],
    },
    "Inkscape": {
        "Windows": [r"C:\Program Files\Inkscape\bin\inkscape.exe"],
        "Darwin": ["/Applications/Inkscape.app"],
        "Linux": ["/usr/bin/inkscape"],
        "which": ["inkscape"],
    },

    # ---- Adobe ----
    "Animate": {
        "Windows": [r"C:\Program Files\Adobe\Adobe Animate *\Animate.exe"],
        "Darwin": ["/Applications/Adobe Animate */Adobe Animate *.app"],
        "Linux": [],
        "which": [],
    },
    "InDesign": {
        "Windows": [r"C:\Program Files\Adobe\Adobe InDesign *\InDesign.exe"],
        "Darwin": ["/Applications/Adobe InDesign */Adobe InDesign *.app"],
        "Linux": [],
        "which": [],
    },
    "Audition": {
        "Windows": [r"C:\Program Files\Adobe\Adobe Audition *\Adobe Audition.exe"],
        "Darwin": ["/Applications/Adobe Audition */Adobe Audition *.app"],
        "Linux": [],
        "which": [],
    },
    "Media Encoder": {
        "Windows": [r"C:\Program Files\Adobe\Adobe Media Encoder *\Adobe Media Encoder.exe"],
        "Darwin": ["/Applications/Adobe Media Encoder */Adobe Media Encoder *.app"],
        "Linux": [],
        "which": [],
    },

    # ---- 3D ----
    "MotionBuilder": {
        "Windows": [r"C:\Program Files\Autodesk\MotionBuilder *\bin\x64\motionbuilder.exe"],
        "Darwin": [],
        "Linux": ["/usr/autodesk/MotionBuilder*/bin/linux_64/motionbuilder"],
        "which": ["motionbuilder"],
    },
    "Mudbox": {
        "Windows": [r"C:\Program Files\Autodesk\Mudbox *\mudbox.exe"],
        "Darwin": ["/Applications/Autodesk/Mudbox */Mudbox *.app"],
        "Linux": [],
        "which": [],
    },
    "Modo": {
        "Windows": [r"C:\Program Files\Foundry\Modo*\modo.exe"],
        "Darwin": ["/Applications/Modo*.app"],
        "Linux": ["/opt/Modo*/modo"],
        "which": [],
    },
    "SpeedTree": {
        "Windows": [r"C:\Program Files\SpeedTree\SpeedTree Modeler*\win64\SpeedTree Modeler*.exe"],
        "Darwin": ["/Applications/SpeedTree Modeler */SpeedTree Modeler *.app"],
        "Linux": [],
        "which": [],
    },
    "Marmoset Toolbag": {
        "Windows": [r"C:\Program Files\Marmoset\Toolbag *\toolbag.exe"],
        "Darwin": ["/Applications/Marmoset Toolbag*.app"],
        "Linux": [],
        "which": [],
    },
    "3DCoat": {
        "Windows": [
            r"C:\Program Files\3DCoat*\3DCoatGL64.exe",
            r"C:\Program Files\3DCoat*\3DCoatDX64.exe",
        ],
        "Darwin": ["/Applications/3DCoat*/3DCoat*.app"],
        "Linux": [],
        "which": [],
    },
    "Substance 3D Sampler": {
        "Windows": [
            r"C:\Program Files\Adobe\Adobe Substance 3D Sampler\Adobe Substance 3D Sampler.exe",
            r"C:\Program Files (x86)\Steam\steamapps\common\Substance 3D Sampler *\Adobe Substance 3D Sampler.exe",
        ],
        "Darwin": [
            "/Applications/Adobe Substance 3D Sampler.app",
            "/Applications/Adobe Substance 3D Sampler/Adobe Substance 3D Sampler.app",
        ],
        "Linux": ["/opt/Adobe/Adobe_Substance_3D_Sampler/Adobe Substance 3D Sampler"],
        "which": [],
    },
    "Substance 3D Stager": {
        "Windows": [
            r"C:\Program Files\Adobe\Adobe Substance 3D Stager\Adobe Substance 3D Stager.exe",
            r"C:\Program Files (x86)\Steam\steamapps\common\Substance 3D Stager *\Adobe Substance 3D Stager.exe",
        ],
        "Darwin": [
            "/Applications/Adobe Substance 3D Stager.app",
            "/Applications/Adobe Substance 3D Stager/Adobe Substance 3D Stager.app",
        ],
        "Linux": ["/opt/Adobe/Adobe_Substance_3D_Stager/Adobe Substance 3D Stager"],
        "which": [],
    },
    "Godot": {
        "Windows": [],
        "Darwin": ["/Applications/Godot*.app"],
        "Linux": ["/usr/bin/godot"],
        "which": ["godot"],
    },
    "VRoid Studio": {
        "Windows": [r"C:\Program Files (x86)\Steam\steamapps\common\VRoid Studio\VRoidStudio.exe"],
        "Darwin": ["/Applications/VRoidStudio.app"],
        "Linux": [],
        "which": [],
    },

    # ---- Video / audio ----
    "Fusion Studio": {
        "Windows": [r"C:\Program Files\Blackmagic Design\Fusion *\Fusion.exe"],
        "Darwin": ["/Applications/Blackmagic Fusion */Fusion.app"],
        "Linux": ["/opt/BlackmagicDesign/Fusion*/Fusion"],
        "which": [],
    },
    "REAPER": {
        "Windows": [r"C:\Program Files\REAPER (x64)\reaper.exe"],
        "Darwin": ["/Applications/REAPER.app"],
        "Linux": ["/opt/REAPER/reaper"],
        "which": ["reaper"],
    },
    "Audacity": {
        "Windows": [r"C:\Program Files\Audacity\Audacity.exe"],
        "Darwin": ["/Applications/Audacity.app"],
        "Linux": ["/usr/bin/audacity"],
        "which": ["audacity"],
    },
    "OBS Studio": {
        "Windows": [r"C:\Program Files\obs-studio\bin\64bit\obs64.exe"],
        "Darwin": ["/Applications/OBS.app"],
        "Linux": ["/usr/bin/obs"],
        "which": ["obs"],
    },
}
