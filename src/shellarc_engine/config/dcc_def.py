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
        "Darwin": ["/Applications/Adobe Substance 3D Painter.app"],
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
        "Darwin": ["/Applications/Adobe Substance 3D Designer.app"],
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
}