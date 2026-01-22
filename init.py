"""
Blender Importer Plugin for Maya

INSTALLATION:
1. Copy this file AND Blender_to_Maya.py to: C:/Program Files/Autodesk/Maya2025/plug-ins/
2. In Maya: Windows > Settings/Preferences > Plug-in Manager
3. Find "BlenderImporter.py" and check "Loaded"
4. A shelf called "BlenderTools" appears with a folder button!

USAGE:
Click the folder button on the BlenderTools shelf and select your .blend file
"""

import sys
import os
import maya.api.OpenMaya as om
import maya.cmds as cmds
import maya.mel as mel

def maya_useNewAPI():
    pass

kPluginName = "BlenderImporter"
kPluginVersion = "1.0"


def initializePlugin(mobject):
    """Called when plugin is loaded in Plugin Manager."""
    mplugin = om.MFnPlugin(mobject, "Tony", kPluginVersion, "Any")
    
    try:
        # Get the directory where THIS plugin file is located
        plugin_path = mplugin.loadPath()
        
        # Add it to Python path
        if plugin_path not in sys.path:
            sys.path.insert(0, plugin_path)
        
        # Create the shelf with button
        create_blender_shelf(plugin_path)
        
        om.MGlobal.displayInfo(f"Blender Importer v{kPluginVersion} loaded!")
        om.MGlobal.displayInfo("Check the 'BlenderTools' shelf!")
        
    except Exception as e:
        om.MGlobal.displayError(f"Failed to load: {e}")
        import traceback
        traceback.print_exc()


def uninitializePlugin(mobject):
    """Called when plugin is unloaded."""
    om.MGlobal.displayInfo(f"Blender Importer v{kPluginVersion} unloaded")


def create_blender_shelf(plugin_path):
    """Create the BlenderTools shelf with import button."""
    
    shelf_name = "BlenderTools"
    
    # Check if shelf already exists
    if cmds.shelfLayout(shelf_name, exists=True):
        return
    
    # Get main shelf
    main_shelf = mel.eval('$tempVar=$gShelfTopLevel')
    
    # Create new shelf tab
    cmds.shelfLayout(shelf_name, parent=main_shelf)
    
    # Button command
    button_command = f'''
import maya.cmds as cmds
import sys

plugin_path = r"{plugin_path}"
if plugin_path not in sys.path:
    sys.path.insert(0, plugin_path)

# Ask for .blend file
file_path = cmds.fileDialog2(
    fileFilter="Blender Files (*.blend)",
    dialogStyle=2,
    caption="Select Blender File to Import",
    fileMode=1
)

if file_path:
    blend_file = file_path[0]
    
    try:
        import Blender_to_Maya as bi
        import importlib
        importlib.reload(bi)
        
        print("\\n" + "="*70)
        print(f"IMPORTING: {{blend_file}}")
        print("="*70)
        
        bi.import_all_objects(blend_file)
        bi.all_blend_object_transform(blend_file)
        #bi.build_bone_shape_mapping(blend_file)
        #bone_transforms = bi.get_custom_bone_transforms(blend_file)
        #bi.create_all_controllers(blend_file)
        #bi.apply_transforms_to_controllers(bone_transforms, blend_file)
        
        print("="*70)
        print("IMPORT COMPLETE!")
        print("="*70)
        
        cmds.confirmDialog(title="Success", message="Import complete!", button="OK")
        
    except ImportError as e:
        cmds.confirmDialog(
            title="Module Not Found",
            message="Could not find Blender_to_Maya.py\\n\\nMake sure it's in: " + plugin_path + "\\n\\nError: " + str(e),
            button="OK",
            icon="critical"
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        cmds.confirmDialog(title="Error", message=f"Import failed: {{str(e)}}", button="OK", icon="critical")
'''
    
    # Create button with folder icon
    cmds.shelfButton(
        command=button_command,
        annotation="Import Blender File (.blend)",
        label="Blender",
        image="folder-closed.png",
        parent=shelf_name,
        sourceType="python"
    )
    
    om.MGlobal.displayInfo(f"Created '{shelf_name}' shelf")
