# ============================================================
# Blender -> Maya : Full Scene Importer (Blender 4.x)
# ============================================================
# Imports: Meshes, Curves, Empties, Cameras, Lights, Armatures
# Recreates: Hierarchy and Collections
# ============================================================

import maya.cmds as cmds
import pathlib
import struct

from blender_asset_tracer.blendfile import BlendFile


# Blender object types (from DNA)
OBJECT_TYPES = {
    0: 'EMPTY',
    1: 'MESH',
    2: 'CURVE',
    3: 'SURF',
    4: 'FONT',
    5: 'MBALL',
    10: 'LAMP',
    11: 'CAMERA',
    12: 'SPEAKER',
    25: 'ARMATURE',
    26: 'LATTICE',
    28: 'GPENCIL',
}

# ------------------------------------------------------------
# Blobal Variables
# ------------------------------------------------------------

BLENDER_OBJECT_TRANSFORMS = {}
BONE_TO_SHAPE_OBJECT = {}

# ------------------------------------------------------------
# Name extraction
# ------------------------------------------------------------
def get_datablock_name(block):
    """Extract the display name from any ID datablock."""
    try:
        full_name = block.get((b'id', b'name'), as_str=True, default="<unnamed>")
        if not full_name or len(full_name) <= 2:
            return "<empty>"
        return full_name[2:]  # Skip 2-char prefix
    except Exception as e:
        return f"<error: {e}>"


# ------------------------------------------------------------
# Extract object transform data
# ------------------------------------------------------------
def get_object_transform(obj_block):
    """Extract location, rotation, and scale from an object."""
    try:
        loc = obj_block.get(b'loc', default=[0, 0, 0])
        rot = obj_block.get(b'rot', default=[0, 0, 0])
        scale = obj_block.get(b'size', default=[1, 1, 1])
        
        # Convert Blender coords to Maya coords
        # Blender: X right, Y forward, Z up -> Maya: X right, Y up, Z forward
        loc_maya = (loc[0], loc[2], -loc[1])
        rot_maya = (rot[0], rot[2], -rot[1])
        scale_maya = (scale[0], scale[2], scale[1])
        
        return {
            'location': loc_maya,
            'rotation': rot_maya,
            'scale': scale_maya
        }
    except Exception as e:
        return {
            'location': (0, 0, 0),
            'rotation': (0, 0, 0),
            'scale': (1, 1, 1)
        }

def all_blend_object_transform(blend_file):
    """Extract transform data for ALL objects and store globally."""
    global BLENDER_OBJECT_TRANSFORMS
    
    blend_path = pathlib.Path(blend_file)
    
    with BlendFile(blend_path) as bf:
        object_blocks = bf.find_blocks_from_code(b'OB')
        
        for obj_block in object_blocks:
            try:
                obj_name = get_datablock_name(obj_block)
                
                # Get transforms
                loc = obj_block.get(b'loc', default=[0, 0, 0])
                rot = obj_block.get(b'rot', default=[0, 0, 0])
                scale = obj_block.get(b'size', default=[1, 1, 1])
                
                # Convert to Maya coordinates AND convert rotation to degrees
                import math
                loc_maya = (loc[0], loc[2], -loc[1])
                rot_maya = (
                    math.degrees(rot[0]), 
                    math.degrees(rot[2]), 
                    math.degrees(-rot[1])
                )  # Now in degrees!
                scale_maya = (scale[0], scale[2], scale[1])
                
                # Convert to Maya coordinates
                loc_maya = (loc[0], loc[2], -loc[1])
                rot_maya = (rot[0], rot[2], -rot[1])
                scale_maya = (scale[0], scale[2], scale[1])
                
                # Store in global dictionary
                BLENDER_OBJECT_TRANSFORMS[obj_name] = {
                    'location': loc_maya,
                    'rotation': rot_maya,
                    'scale': scale_maya
                }
                
            except Exception as e:
                continue
    
    return BLENDER_OBJECT_TRANSFORMS
# ------------------------------------------------------------
# Extract mesh data
# ------------------------------------------------------------
def extract_mesh_data(mesh_block, bf):
    """Extract vertices and faces from a Mesh datablock."""
    mesh_data = {
        'vertices': [],
        'faces': [],
        'edges': []
    }
    
    try:
        totvert = mesh_block.get(b'totvert', default=0)
        totpoly = mesh_block.get(b'totpoly', default=0)
        totloop = mesh_block.get(b'totloop', default=0)
        totedge = mesh_block.get(b'totedge', default=0)
        
        if totvert == 0:
            return mesh_data
        
        # Extract VERTICES
        vdata_layers = mesh_block.get((b'vdata', b'layers'), default=0)
        vdata_totlayer = mesh_block.get((b'vdata', b'totlayer'), default=0)
        
        if vdata_layers != 0 and vdata_totlayer > 0:
            layers_block = bf.dereference_pointer(vdata_layers)
            if layers_block:
                for i in range(vdata_totlayer):
                    try:
                        data_ptr = layers_block.get(b'data', array_index=i)
                        if data_ptr != 0:
                            data_block = bf.dereference_pointer(data_ptr)
                            if data_block and data_block.has_field(b'x'):
                                for v in range(totvert):
                                    x = data_block.get(b'x', array_index=v)
                                    y = data_block.get(b'y', array_index=v)
                                    z = data_block.get(b'z', array_index=v)
                                    mesh_data['vertices'].append((x, z, -y))
                                break
                    except:
                        continue
        
        # Extract EDGES
        if totedge > 0:
            edata_layers = mesh_block.get((b'edata', b'layers'), default=0)
            edata_totlayer = mesh_block.get((b'edata', b'totlayer'), default=0)
            
            if edata_layers != 0 and edata_totlayer > 0:
                layers_block = bf.dereference_pointer(edata_layers)
                if layers_block:
                    for i in range(edata_totlayer):
                        try:
                            data_ptr = layers_block.get(b'data', array_index=i)
                            if data_ptr != 0:
                                data_block = bf.dereference_pointer(data_ptr)
                                if data_block:
                                    has_x = data_block.has_field(b'x')
                                    has_v1 = data_block.has_field(b'v1')
                                    
                                    if has_x or has_v1:
                                        for e in range(totedge):
                                            if has_x:
                                                v1 = data_block.get(b'x', array_index=e)
                                                v2 = data_block.get(b'y', array_index=e)
                                            else:
                                                v1 = data_block.get(b'v1', array_index=e)
                                                v2 = data_block.get(b'v2', array_index=e)
                                            mesh_data['edges'].append((v1, v2))
                                        break
                        except:
                            continue
        
        # Extract FACES
        if totpoly > 0 and totloop > 0:
            poly_offset_ptr = mesh_block.get(b'poly_offset_indices', default=0)
            
            if poly_offset_ptr != 0:
                ldata_layers = mesh_block.get((b'ldata', b'layers'), default=0)
                ldata_totlayer = mesh_block.get((b'ldata', b'totlayer'), default=0)
                
                loop_data_block = None
                if ldata_layers != 0:
                    llayers_block = bf.dereference_pointer(ldata_layers)
                    if llayers_block:
                        for i in range(ldata_totlayer):
                            try:
                                data_ptr = llayers_block.get(b'data', array_index=i)
                                if data_ptr != 0:
                                    test_block = bf.dereference_pointer(data_ptr)
                                    if test_block and test_block.has_field(b'i'):
                                        loop_data_block = test_block
                                        break
                            except:
                                continue
                
                if loop_data_block:
                    poly_offset_block = bf.dereference_pointer(poly_offset_ptr)
                    if poly_offset_block:
                        raw_data = poly_offset_block.raw_data()
                        endian_char = '<' if bf.header.is_little_endian else '>'
                        num_offsets = len(raw_data) // 4
                        offsets = struct.unpack(f'{endian_char}{num_offsets}i', raw_data)
                        
                        for p in range(totpoly):
                            try:
                                loopstart = offsets[p]
                                loopend = offsets[p + 1]
                                
                                face_verts = []
                                for j in range(loopend - loopstart):
                                    v = loop_data_block.get(b'i', array_index=loopstart + j)
                                    face_verts.append(v)
                                
                                mesh_data['faces'].append(list(reversed(face_verts)))
                            except:
                                pass
    
    except Exception as e:
        print(f"      Error extracting mesh: {e}")
    
    return mesh_data


# ------------------------------------------------------------
# Create Maya mesh
# ------------------------------------------------------------
def create_maya_mesh(name, mesh_data, allow_no_faces=False):
    """Create a Maya mesh from extracted data."""
    vertices = mesh_data['vertices']
    faces = mesh_data['faces']
    edges = mesh_data['edges']
    
    if not vertices:
        return None
    
    # Create as NURBS curve if no faces (bone shapes)
    if not faces and allow_no_faces and vertices and edges:
        try:
            group_name = make_name_safe(name)
            main_group = cmds.group(empty=True, name=group_name)
            
            created_curves = []
            for v1_idx, v2_idx in edges:
                if v1_idx < len(vertices) and v2_idx < len(vertices):
                    v1 = vertices[v1_idx]
                    v2 = vertices[v2_idx]
                    curve = cmds.curve(d=1, p=[v1, v2], k=[0, 1])
                    created_curves.append(curve)
            
            if created_curves:
                for curve in created_curves:
                    shapes = cmds.listRelatives(curve, shapes=True, fullPath=True)
                    if shapes:
                        cmds.parent(shapes[0], main_group, relative=True, shape=True)
                    cmds.delete(curve)
            
            return main_group
            
        except Exception as e:
            print(f"      Error creating curve: {e}")
            return None
    
    # Create as locator if only vertices
    if not faces and allow_no_faces and vertices and not edges:
        return create_maya_empty(name)
    
    if not faces:
        return None
    
    # Create mesh with faces
    try:
        import maya.OpenMaya as om
        
        mesh_fn = om.MFnMesh()
        points = om.MFloatPointArray()
        
        for v in vertices:
            points.append(v[0], v[1], v[2])
        
        polygon_counts = om.MIntArray()
        for face in faces:
            polygon_counts.append(len(face))
        
        polygon_connects = om.MIntArray()
        for face in faces:
            for v_idx in face:
                polygon_connects.append(v_idx)
        
        parent = om.MObject()
        new_mesh = mesh_fn.create(len(vertices), len(faces), points, polygon_counts, polygon_connects, parent)
        
        shape_dag_path = om.MDagPath()
        mesh_fn.getPath(shape_dag_path)
        shape_name = shape_dag_path.fullPathName() or shape_dag_path.partialPathName()
        
        if not shape_name:
            return None
        
        parents = cmds.listRelatives(shape_name, parent=True, fullPath=True)
        if not parents:
            return None
        
        transform_name = parents[0]
        safe_name = make_name_safe(name)
        final_name = cmds.rename(transform_name, safe_name)
        
        return final_name
        
    except Exception as e:
        print(f"      Error creating mesh: {e}")
        return None


# ------------------------------------------------------------
# Create Maya empty (locator)
# ------------------------------------------------------------
def create_maya_empty(name):
    """Create a Maya locator (half default size)."""
    try:
        locator = cmds.spaceLocator(name=make_name_safe(name))[0]
        
        # Get the actual shape node (usually the first/only shape)
        shape = cmds.listRelatives(locator, shapes=True, fullPath=True)[0]
        
        # Scale the shape's local display size (cleanest way)
        cmds.setAttr(f"{shape}.localScale", 0.5, 0.5, 0.5)
        
        return locator
        
    except Exception as e:
        print(f"Error creating locator '{name}': {str(e)}")
        return None


# ------------------------------------------------------------
# Create Maya curve
# ------------------------------------------------------------
def create_maya_curve(name, curve_block, bf):
    """Create a Maya NURBS circle curve (half default size)."""
    try:
        # Create the circle (ch=False = no history/construction node kept)
        curve_transform, circle_shape = cmds.circle(
            name=make_name_safe(name),
            ch=False,
            normal=(0, 1, 0),          # optional: make it face Y-up (common for controls)
            radius=1.0                 # explicit default = 1.0
        )[0:2]  # returns [transform, shape]

        # Get shape reliably (usually already have it, but for safety)
        shape = cmds.listRelatives(curve_transform, shapes=True, fullPath=True)[0]

        # Scale display size to half (localScale affects CV positions visually)
        cmds.setAttr(f"{shape}.localScale", 0.5, 0.5, 0.5)

        return curve_transform

    except Exception as e:
        print(f"Failed to create curve '{name}': {str(e)}")
        return None

def apply_object_transforms(maya_node, location, rotation, scale):
    """Apply transforms to Maya object using the working CV-scaling method.
    
    Args:
        maya_node: Name of Maya object
        location: [x, y, z] translation
        rotation: [x, y, z] rotation in radians
        scale: [x, y, z] scale values
    """
    try:
        import math
        
        # Apply translation
        cmds.setAttr(f"{maya_node}.translateX", location[0])
        cmds.setAttr(f"{maya_node}.translateY", location[1])
        cmds.setAttr(f"{maya_node}.translateZ", location[2])
        
        # Apply rotation (convert radians to degrees)
        cmds.setAttr(f"{maya_node}.rotateX", math.degrees(rotation[0]))
        cmds.setAttr(f"{maya_node}.rotateY", math.degrees(rotation[1]))
        cmds.setAttr(f"{maya_node}.rotateZ", math.degrees(rotation[2]))
        
        # Apply scale using the WORKING method (scales CVs/geometry)
        cmds.select(maya_node, replace=True)
        cmds.scale(scale[0], scale[1], scale[2], relative=True, objectSpace=True)
        cmds.select(clear=True)
        
        return True
        
    except Exception as e:
        print(f"      ⚠ Failed to apply transform to {maya_node}: {e}")
        return False
# ------------------------------------------------------------
# Create Maya camera
# ------------------------------------------------------------
def create_maya_camera(name):
    """Create a Maya camera."""
    try:
        camera = cmds.camera(name=make_name_safe(name))[0]
        return camera
    except:
        return None


# ------------------------------------------------------------
# Create Maya light
# ------------------------------------------------------------
def create_maya_light(name):
    """Create a Maya light."""
    try:
        light = cmds.pointLight(name=make_name_safe(name))
        transform = cmds.listRelatives(light, parent=True)[0]
        transform = cmds.rename(transform, make_name_safe(name))
        return transform
    except:
        return None


def extract_collections(bf):
    """Extract all collections and their memberships with visibility data."""
    collections = {}
    
    try:
        collection_blocks = bf.find_blocks_from_code(b'GR')
        print(f"\nFound {len(collection_blocks)} collection(s)")
        
        for coll_block in collection_blocks:
            coll_name = get_datablock_name(coll_block)
            coll_addr = coll_block.addr_old
            
            # Extract visibility flag
            # In Blender, collections have a 'flag' field with hide bits
            # COLLECTION_HIDE_VIEWPORT = (1 << 0) = 1
            # COLLECTION_HIDE_RENDER = (1 << 1) = 2
            flag = coll_block.get(b'flag', default=0)
            is_hidden_viewport = bool(flag & 1)  # Check bit 0
            is_hidden_render = bool(flag & 2)    # Check bit 1
            
            members = []
            gobject_first = coll_block.get((b'gobject', b'first'), default=0)
            
            if gobject_first != 0:
                current_ptr = gobject_first
                while current_ptr != 0:
                    try:
                        coll_obj_block = bf.dereference_pointer(current_ptr)
                        if coll_obj_block:
                            obj_ptr = coll_obj_block.get(b'ob', default=0)
                            if obj_ptr != 0:
                                members.append(obj_ptr)
                            current_ptr = coll_obj_block.get(b'next', default=0)
                        else:
                            break
                    except:
                        break
            
            child_collections = []
            children_first = coll_block.get((b'children', b'first'), default=0)
            
            if children_first != 0:
                current_ptr = children_first
                while current_ptr != 0:
                    try:
                        child_link = bf.dereference_pointer(current_ptr)
                        if child_link:
                            child_coll_ptr = child_link.get(b'collection', default=0)
                            if child_coll_ptr != 0:
                                child_collections.append(child_coll_ptr)
                            current_ptr = child_link.get(b'next', default=0)
                        else:
                            break
                    except:
                        break
            
            collections[coll_addr] = {
                'name': coll_name,
                'members': members,
                'children': child_collections,
                'maya_set': None,
                'is_hidden_viewport': is_hidden_viewport,
                'is_hidden_render': is_hidden_render
            }
            
            hidden_str = " [HIDDEN]" if is_hidden_viewport else ""
            print(f"  {coll_name} ({len(members)} members, {len(child_collections)} children){hidden_str}")
    
    except Exception as e:
        print(f"Error extracting collections: {e}")
    
    return collections


# ============================================================
# Extract collections
# ============================================================


def apply_collection_visibility(collections):
    """Apply visibility from Blender collections to Maya sets."""
    print("\n" + "="*70)
    print("Applying collection visibility...")
    print("="*70)
    
    hidden_count = 0
    visible_count = 0
    
    for coll_addr, coll_info in collections.items():
        maya_set = coll_info['maya_set']
        if not maya_set:
            continue
        
        is_hidden = coll_info['is_hidden_viewport']
        
        # Hide/show all members of this set
        try:
            set_members = cmds.sets(maya_set, query=True)
            if set_members:
                for member in set_members:
                    # Skip nested sets (only hide actual objects)
                    if cmds.objectType(member) == 'objectSet':
                        continue
                    
                    try:
                        # Set visibility attribute
                        if cmds.objExists(f"{member}.visibility"):
                            cmds.setAttr(f"{member}.visibility", 0 if is_hidden else 1)
                        
                        # Also handle shape nodes for meshes
                        shapes = cmds.listRelatives(member, shapes=True, fullPath=True) or []
                        for shape in shapes:
                            if cmds.objExists(f"{shape}.visibility"):
                                cmds.setAttr(f"{shape}.visibility", 0 if is_hidden else 1)
                    except Exception as e:
                        pass  # Skip if can't set visibility on this object
                
                if is_hidden:
                    hidden_count += 1
                    print(f"  ✓ Hidden: {coll_info['name']} ({len(set_members)} members)")
                else:
                    visible_count += 1
        
        except Exception as e:
            print(f"  ✗ Failed to apply visibility to {coll_info['name']}: {e}")
    
    print(f"\nVisibility Summary:")
    print(f"  Hidden collections: {hidden_count}")
    print(f"  Visible collections: {visible_count}")


def create_maya_sets(collections, object_data):
    """Create Maya sets for Blender collections with hierarchy."""
    print("\n" + "="*70)
    print("Creating collection sets...")
    print("="*70)
    
    # First pass: Create all sets
    for coll_addr, coll_info in collections.items():
        coll_name = coll_info['name']
        safe_name = coll_name.replace(' ', '_')
        
        if cmds.objExists(safe_name):
            counter = 1
            base_name = safe_name
            while cmds.objExists(safe_name):
                safe_name = f"{base_name}{counter}"
                counter += 1
        
        try:
            maya_set = cmds.sets(name=safe_name, empty=True)
            coll_info['maya_set'] = maya_set
            
            members_added = 0
            for member_ptr in coll_info['members']:
                obj_info = object_data.get(member_ptr)
                if obj_info and obj_info['maya_node']:
                    try:
                        cmds.sets(obj_info['maya_node'], add=maya_set)
                        members_added += 1
                    except:
                        pass
            
            print(f"  ✓ {coll_name} ({members_added} members)")
            
        except Exception as e:
            print(f"  ✗ {coll_name}: {e}")
    
    # Second pass: Build hierarchy
    print("\nBuilding collection hierarchy...")
    for coll_addr, coll_info in collections.items():
        parent_set = coll_info['maya_set']
        if not parent_set:
            continue
        
        for child_addr in coll_info['children']:
            child_info = collections.get(child_addr)
            if child_info and child_info['maya_set']:
                try:
                    cmds.sets(child_info['maya_set'], add=parent_set)
                    print(f"  {coll_info['name']} → {child_info['name']}")
                except:
                    pass
    
    # Third pass: Apply visibility
    apply_collection_visibility(collections)


# ------------------------------------------------------------
# Make name Maya-safe
# ------------------------------------------------------------
def make_name_safe(name):
    """Convert Blender name to Maya-safe name."""
    safe_name = name.replace(' ', '_')
    safe_name = safe_name.replace('.', '_')
    safe_name = safe_name.replace(':', '_')
    safe_name = safe_name.replace('|', '_')
    safe_name = safe_name.replace('/', '_')
    safe_name = safe_name.replace('\\', '_')
    safe_name = safe_name.strip('_')
    
    if safe_name and safe_name[0].isdigit():
        safe_name = 'obj_' + safe_name
    
    if not safe_name:
        safe_name = 'imported_object'
    
    if cmds.objExists(safe_name):
        counter = 1
        while cmds.objExists(f"{safe_name}{counter}"):
            counter += 1
        safe_name = f"{safe_name}{counter}"
    
    return safe_name



# ------------------------------------------------------------
# Extract armature and bones
# ------------------------------------------------------------
def extract_armature_data(armature_block, bf, armature_obj_block):
    """Extract bone hierarchy and custom shape data from an Armature datablock."""
    armature_data = {
        'bones': [],
        'bone_map': {}  # Maps pointer address to bone info
    }
    
    try:
        print(f"      Armature DNA type: {armature_block.dna_type_name}")
        
        # Read bonebase ListBase structure manually
        bone_first = 0
        bone_last = 0
        
        try:
            armature_struct = armature_block.dna_type
            for field in armature_struct.fields:
                if field.name.name_only == b'bonebase':
                    # Manually read the ListBase at this offset
                    import os
                    bf.fileobj.seek(armature_block.file_offset + field.offset, os.SEEK_SET)
                    
                    # ListBase is two pointers: first and last
                    endian = bf.header.endian
                    ps = bf.header.pointer_size
                    
                    bone_first = endian.read_pointer(bf.fileobj, ps)
                    bone_last = endian.read_pointer(bf.fileobj, ps)
                    
                    print(f"      Found bone list: first=0x{bone_first:x}, last=0x{bone_last:x}")
                    break
        except Exception as e:
            print(f"      Error reading bonebase: {e}")
            import traceback
            traceback.print_exc()
        
        if bone_first == 0 or bone_first is None:
            print(f"      ERROR: Could not find bone list!")
            return armature_data
        
        print(f"\n      Reading bones from 0x{bone_first:x}...")
        print(f"      {'='*60}")
        
        # First pass: Read all bones from linked list
        current_ptr = bone_first
        bone_count = 0
        max_iterations = 2000
        seen_pointers = set()
        
        while current_ptr != 0 and bone_count < max_iterations:
            if current_ptr in seen_pointers:
                print(f"        ERROR: Circular reference detected at 0x{current_ptr:x}")
                break
            seen_pointers.add(current_ptr)
            
            try:
                bone_block = bf.dereference_pointer(current_ptr)
                if not bone_block:
                    print(f"        Could not dereference bone pointer 0x{current_ptr:x}")
                    break
                
                if bone_count == 0:
                    print(f"        Bone DNA type: {bone_block.dna_type_name}")
                    print(f"")
                
                # Get bone name
                bone_name = bone_block.get(b'name', as_str=True, default=f"bone_{bone_count}")
                
                # Get bone positions
                head = bone_block.get(b'arm_head', default=[0, 0, 0])
                tail = bone_block.get(b'arm_tail', default=[0, 0, 0])
                
                # Get parent pointer
                parent_ptr = bone_block.get(b'parent', default=0)
                
                # Check if this bone has children stored in childbase
                childbase_first = 0
                try:
                    bone_struct = bone_block.dna_type
                    for field in bone_struct.fields:
                        if field.name.name_only == b'childbase':
                            import os
                            bf.fileobj.seek(bone_block.file_offset + field.offset, os.SEEK_SET)
                            endian = bf.header.endian
                            ps = bf.header.pointer_size
                            childbase_first = endian.read_pointer(bf.fileobj, ps)
                            break
                except:
                    pass
                
                # Get additional info
                layer = bone_block.get(b'layer', default=None)
                flag = bone_block.get(b'flag', default=None)
                
                # Convert to Maya coords
                head_maya = (head[0], head[2], -head[1])
                tail_maya = (tail[0], tail[2], -tail[1])
                
                bone_info = {
                    'name': bone_name,
                    'head': head_maya,
                    'tail': tail_maya,
                    'parent_ptr': parent_ptr,
                    'blender_ptr': current_ptr,
                    'parent_name': None,
                    'maya_joint': None,
                    'layer': layer,
                    'flag': flag,
                    'childbase_first': childbase_first,
                    'children': [],
                    'custom_shape_ptr': 0  # Will be filled from pose data
                }
                
                armature_data['bones'].append(bone_info)
                armature_data['bone_map'][current_ptr] = bone_info
                
                # Print bone info
                parent_status = "ROOT" if parent_ptr == 0 else f"child"
                layer_info = f" L{layer}" if layer is not None else ""
                child_info = f" [has children]" if childbase_first != 0 else ""
                
                print(f"        [{bone_count+1:3d}] {bone_name:30s} {parent_status:6s}{layer_info}{child_info}")
                
                bone_count += 1
                
                # Get next bone
                next_ptr = bone_block.get(b'next', default=0)
                
                if next_ptr == 0:
                    print(f"\n        Reached end of bone list")
                    break
                
                current_ptr = next_ptr
                
            except Exception as e:
                print(f"        Error reading bone {bone_count}: {e}")
                import traceback
                traceback.print_exc()
                break
        
        if bone_count >= max_iterations:
            print(f"        WARNING: Hit safety limit of {max_iterations} bones!")
        
        print(f"      {'='*60}")
        print(f"\n      Building bone hierarchy...")
        
        # [Keep all the existing hierarchy building code...]
        # Now recursively read children from childbase
        def read_children_recursive(parent_bone_info, depth=0):
            """Recursively read child bones from childbase."""
            if parent_bone_info['childbase_first'] == 0:
                return
            
            indent = "        " + "  " * depth
            child_ptr = parent_bone_info['childbase_first']
            child_count = 0
            seen_children = set()
            
            while child_ptr != 0 and child_ptr not in seen_children:
                seen_children.add(child_ptr)
                
                try:
                    child_block = bf.dereference_pointer(child_ptr)
                    if not child_block:
                        break
                    
                    child_name = child_block.get(b'name', as_str=True, default=f"child_{child_count}")
                    child_head = child_block.get(b'arm_head', default=[0, 0, 0])
                    child_tail = child_block.get(b'arm_tail', default=[0, 0, 0])
                    child_layer = child_block.get(b'layer', default=None)
                    child_flag = child_block.get(b'flag', default=None)
                    
                    # Get child's childbase
                    child_childbase_first = 0
                    try:
                        child_struct = child_block.dna_type
                        for field in child_struct.fields:
                            if field.name.name_only == b'childbase':
                                import os
                                bf.fileobj.seek(child_block.file_offset + field.offset, os.SEEK_SET)
                                endian = bf.header.endian
                                ps = bf.header.pointer_size
                                child_childbase_first = endian.read_pointer(bf.fileobj, ps)
                                break
                    except:
                        pass
                    
                    # Convert to Maya coords
                    child_head_maya = (child_head[0], child_head[2], -child_head[1])
                    child_tail_maya = (child_tail[0], child_tail[2], -child_tail[1])
                    
                    child_info = {
                        'name': child_name,
                        'head': child_head_maya,
                        'tail': child_tail_maya,
                        'parent_ptr': parent_bone_info['blender_ptr'],
                        'blender_ptr': child_ptr,
                        'parent_name': parent_bone_info['name'],
                        'maya_joint': None,
                        'layer': child_layer,
                        'flag': child_flag,
                        'childbase_first': child_childbase_first,
                        'children': [],
                        'custom_shape_ptr': 0
                    }
                    
                    armature_data['bones'].append(child_info)
                    armature_data['bone_map'][child_ptr] = child_info
                    parent_bone_info['children'].append(child_ptr)
                    
                    has_children_mark = " [+]" if child_childbase_first != 0 else ""
                    print(f"{indent}└─ {child_name}{has_children_mark}")
                    
                    # Recursively read this child's children
                    read_children_recursive(child_info, depth + 1)
                    
                    # Get next sibling
                    child_next = child_block.get(b'next', default=0)
                    if child_next == 0:
                        break
                    child_ptr = child_next
                    child_count += 1
                    
                except Exception as e:
                    print(f"{indent}Error reading child: {e}")
                    break
        
        # Read children for all bones we found in the main list
        print(f"      Reading child bones from childbase structures...")
        for bone_info in list(armature_data['bones']):
            if bone_info['childbase_first'] != 0:
                print(f"      {bone_info['name']}:")
                read_children_recursive(bone_info, depth=1)
        
        # Second pass: Resolve parent names
        hierarchy_built = 0
        for bone_info in armature_data['bones']:
            if bone_info['parent_name']:
                hierarchy_built += 1
            elif bone_info['parent_ptr'] != 0:
                parent_bone = armature_data['bone_map'].get(bone_info['parent_ptr'])
                if parent_bone:
                    bone_info['parent_name'] = parent_bone['name']
                    hierarchy_built += 1
        
        # NEW: Extract custom shapes from pose data
        print(f"\n      Reading custom shapes from pose data...")
        pose_ptr = armature_obj_block.get(b'pose', default=0)
        if pose_ptr != 0:
            try:
                pose_block = bf.dereference_pointer(pose_ptr)
                if pose_block:
                    # Get chanbase (pose channels)
                    chanbase_first = 0
                    pose_struct = pose_block.dna_type
                    for field in pose_struct.fields:
                        if field.name.name_only == b'chanbase':
                            import os
                            bf.fileobj.seek(pose_block.file_offset + field.offset, os.SEEK_SET)
                            endian = bf.header.endian
                            ps = bf.header.pointer_size
                            chanbase_first = endian.read_pointer(bf.fileobj, ps)
                            break
                    
                    if chanbase_first != 0:
                        current_pchan = chanbase_first
                        shapes_found = 0
                        seen_pchans = set()
                        
                        while current_pchan != 0 and current_pchan not in seen_pchans:
                            seen_pchans.add(current_pchan)
                            
                            try:
                                pchan_block = bf.dereference_pointer(current_pchan)
                                if not pchan_block:
                                    break
                                
                                pchan_name = pchan_block.get(b'name', as_str=True, default="")
                                custom_shape_ptr = pchan_block.get(b'custom', default=0)
                                
                                # Find matching bone and store custom shape pointer
                                if custom_shape_ptr != 0:
                                    for bone_info in armature_data['bones']:
                                        if bone_info['name'] == pchan_name:
                                            bone_info['custom_shape_ptr'] = custom_shape_ptr
                                            shapes_found += 1
                                            break
                                
                                current_pchan = pchan_block.get(b'next', default=0)
                            except:
                                break
                        
                        print(f"        Found {shapes_found} bones with custom shapes")
            except Exception as e:
                print(f"        Error reading pose data: {e}")
        
        root_bones = [b for b in armature_data['bones'] if not b['parent_name']]
        
        print(f"\n      Summary:")
        print(f"        Total bones: {len(armature_data['bones'])}")
        print(f"        Root bones: {len(root_bones)}")
        print(f"        Child bones: {len(armature_data['bones']) - len(root_bones)}")
        print(f"        Parent relationships: {hierarchy_built}")
        
    except Exception as e:
        print(f"      ERROR extracting armature: {e}")
        import traceback
        traceback.print_exc()
    
    return armature_data


def create_maya_skeleton(armature_name, armature_data):
    """Create Maya joints from extracted armature data (half-size joints)."""
    if not armature_data['bones']:
        return None
    
    print(f"\n      Creating Maya skeleton with {len(armature_data['bones'])} bones...")
    print(f"      {'='*60}")
    
    created_bones = {}
    
    def create_bone_with_children(bone_info, depth=0):
        """Create bone and recursively create its children."""
        blender_ptr = bone_info['blender_ptr']
        
        if blender_ptr in created_bones:
            return created_bones[blender_ptr]
        
        indent = "        " + "  " * depth
        
        safe_name = make_name_safe(bone_info['name'])
        
        cmds.select(clear=True)
        
        parent_joint = None
        if bone_info['parent_name']:
            for b in armature_data['bones']:
                if b['name'] == bone_info['parent_name']:
                    if b['blender_ptr'] not in created_bones:
                        parent_joint = create_bone_with_children(b, depth)
                    else:
                        parent_joint = created_bones[b['blender_ptr']]
                    break
            
            if parent_joint:
                cmds.select(parent_joint)
        
        head = bone_info['head']
        tail = bone_info['tail']
        
        joint = cmds.joint(
            name=safe_name,
            position=head,
            radius=0.5
        )
        created_bones[blender_ptr] = joint
        bone_info['maya_joint'] = joint
        
        if parent_joint:
            print(f"{indent}✓ {bone_info['name']} (child of {bone_info['parent_name']})")
        else:
            print(f"{indent}✓ {bone_info['name']} (ROOT)")
        
        if bone_info['children']:
            for child_ptr in bone_info['children']:
                child_bone = armature_data['bone_map'].get(child_ptr)
                if child_bone:
                    create_bone_with_children(child_bone, depth + 1)
        else:
            cmds.select(joint)
            end_joint_name = safe_name + "_end"
            end_joint = cmds.joint(
                name=end_joint_name,
                position=tail,
                radius=0.5
            )
            print(f"{indent}  └─ {end_joint_name} (end effector)")
        
        return joint
    
    root_bones = [b for b in armature_data['bones'] if not b['parent_name']]
    
    print(f"      Creating {len(root_bones)} root bone(s) and their hierarchies...")
    print(f"")
    
    root_joints = []
    for root_bone in root_bones:
        root_joint = create_bone_with_children(root_bone, depth=0)
        if root_joint:
            root_joints.append(root_joint)
    
    print(f"")
    print(f"      {'='*60}")
    print(f"      Bones created: {len(created_bones)}/{len(armature_data['bones'])}")
    
    # Hide all joints in the viewport (after everything is created)
    panels = cmds.getPanel(type='modelPanel')
    for panel in panels:
        cmds.modelEditor(panel, edit=True, joints=False)
    print("      ✓ Joints hidden in viewport for cleaner view")
    
    # Group roots under armature name
    if root_joints:
        armature_group = make_name_safe(armature_name)
        if len(root_joints) == 1:
            try:
                final_name = cmds.rename(root_joints[0], armature_group)
                print(f"      ✓ Skeleton complete: {final_name}")
                return final_name
            except:
                print(f"      ✓ Skeleton complete: {root_joints[0]}")
                return root_joints[0]
        else:
            group = cmds.group(empty=True, name=armature_group)
            print(f"      ✓ Grouping {len(root_joints)} root bones under: {group}")
            for root in root_joints:
                try:
                    cmds.parent(root, group)
                except Exception as e:
                    print(f"        Warning: Could not parent {root} to group: {e}")
            return group
    
    return None


# ============================================================
# VERIFICATION FUNCTIONS
# ============================================================

def compare_bone_positions(filepath, maya_armature_name):
    """Compare Blender bone positions with Maya joint positions."""
    print(f"\n{'='*70}")
    print(f"BONE POSITION VERIFICATION")
    print(f"{'='*70}")
    
    blend_path = pathlib.Path(filepath)
    mismatches = []
    
    with BlendFile(blend_path) as bf:
        obj_blocks = bf.find_blocks_from_code(b'OB')
        armature_block = None
        
        for obj_block in obj_blocks:
            obj_name = get_datablock_name(obj_block)
            obj_type_id = obj_block.get(b'type', default=-1)
            obj_type = OBJECT_TYPES.get(obj_type_id, '')
            
            if obj_type == 'ARMATURE' and maya_armature_name.replace('_', ' ').lower() in obj_name.lower():
                data_ptr = obj_block.get(b'data', default=0)
                if data_ptr != 0:
                    armature_block = bf.dereference_pointer(data_ptr)
                break
        
        if not armature_block:
            print("Could not find armature in blend file")
            return
        
        # Extract bone data (suppress verbose output)
        import sys
        from io import StringIO
        old_stdout = sys.stdout
        sys.stdout = StringIO()
        
        armature_data = extract_armature_data(armature_block, bf)
        
        sys.stdout = old_stdout
        
        print(f"\nComparing {len(armature_data['bones'])} bones...")
        print(f"{'Maya Joint':<35} {'Blender Bone':<35} {'Status':<8} {'Diff'}")
        print(f"{'-'*90}")
        
        for bone_info in armature_data['bones']:
            blender_name = bone_info['name']
            blender_head = bone_info['head']
            
            # Convert name to Maya format (without checking existence)
            maya_joint_base = blender_name.replace('.', '_').replace(' ', '_').replace(':', '_')
            
            # Check if it exists
            found_joint = None
            if cmds.objExists(maya_joint_base):
                found_joint = maya_joint_base
            else:
                for i in range(1, 10):
                    test_name = f"{maya_joint_base}{i}"
                    if cmds.objExists(test_name):
                        found_joint = test_name
                        break
            
            if not found_joint:
                print(f"{maya_joint_base:<35} {blender_name:<35} {'MISSING':<8} N/A")
                mismatches.append(blender_name)
                continue
            
            maya_pos = cmds.xform(found_joint, q=True, translation=True, worldSpace=True)
            
            import math
            diff = math.sqrt(
                (blender_head[0] - maya_pos[0])**2 +
                (blender_head[1] - maya_pos[1])**2 +
                (blender_head[2] - maya_pos[2])**2
            )
            
            match_str = "OK" if diff < 0.001 else "DIFF"
            
            if diff >= 0.001:
                mismatches.append(blender_name)
                print(f"{found_joint:<35} {blender_name:<35} {match_str:<8} {diff:.6f}")
        
        print(f"{'-'*90}")
        print(f"\nSummary:")
        print(f"  Total bones: {len(armature_data['bones'])}")
        print(f"  Matching: {len(armature_data['bones']) - len(mismatches)}")
        print(f"  Mismatches: {len(mismatches)}")
        
        if mismatches:
            print(f"\n  First 10 bones with issues:")
            for bone in mismatches[:10]:
                maya_name = bone.replace('.', '_').replace(' ', '_')
                print(f"    - {bone} -> {maya_name}")
            if len(mismatches) > 10:
                print(f"    ... and {len(mismatches) - 10} more")


def verify_bone_hierarchy(filepath, maya_armature_name):
    """Verify that Maya hierarchy matches Blender hierarchy."""
    print(f"\n{'='*70}")
    print(f"BONE HIERARCHY VERIFICATION")
    print(f"{'='*70}")
    
    blend_path = pathlib.Path(filepath)
    hierarchy_errors = []
    
    with BlendFile(blend_path) as bf:
        obj_blocks = bf.find_blocks_from_code(b'OB')
        armature_block = None
        
        for obj_block in obj_blocks:
            obj_name = get_datablock_name(obj_block)
            obj_type_id = obj_block.get(b'type', default=-1)
            obj_type = OBJECT_TYPES.get(obj_type_id, '')
            
            if obj_type == 'ARMATURE' and maya_armature_name.replace('_', ' ').lower() in obj_name.lower():
                data_ptr = obj_block.get(b'data', default=0)
                if data_ptr != 0:
                    armature_block = bf.dereference_pointer(data_ptr)
                break
        
        if not armature_block:
            print("Could not find armature")
            return
        
        import sys
        from io import StringIO
        old_stdout = sys.stdout
        sys.stdout = StringIO()
        
        armature_data = extract_armature_data(armature_block, bf)
        
        sys.stdout = old_stdout
        
        print(f"\nVerifying hierarchy for {len(armature_data['bones'])} bones...")
        print(f"")
        
        for bone_info in armature_data['bones']:
            bone_name = bone_info['name']
            blender_parent = bone_info['parent_name']
            
            maya_joint = bone_name.replace('.', '_').replace(' ', '_')
            
            if not cmds.objExists(maya_joint):
                continue
            
            maya_parents = cmds.listRelatives(maya_joint, parent=True, type='joint')
            maya_parent = maya_parents[0] if maya_parents else None
            
            if blender_parent:
                expected_maya_parent = blender_parent.replace('.', '_').replace(' ', '_')
                if maya_parent != expected_maya_parent:
                    error = f"  ✗ {bone_name}: Expected parent '{blender_parent}' but has '{maya_parent}'"
                    print(error)
                    hierarchy_errors.append(bone_name)
            else:
                if maya_parent and cmds.nodeType(maya_parent) == 'joint':
                    error = f"  ✗ {bone_name}: Should be root but has parent '{maya_parent}'"
                    print(error)
                    hierarchy_errors.append(bone_name)
        
        if not hierarchy_errors:
            print("  ✓ All bone hierarchies match!")
        
        print(f"\nSummary:")
        print(f"  Total bones: {len(armature_data['bones'])}")
        print(f"  Hierarchy errors: {len(hierarchy_errors)}")


def verify_import(filepath, maya_armature_name):
    """Run all verification tests."""
    verify_bone_hierarchy(filepath, maya_armature_name)
    compare_bone_positions(filepath, maya_armature_name)


# ------------------------------------------------------------
# Extract vertex groups and bind to rig
# ------------------------------------------------------------

def extract_vertex_groups(mesh_block, bf):
    """Extract vertex groups and their weights from a mesh."""
    vertex_groups = {
        'groups': [],      # List of group names
        'weights': {}      # {vertex_index: [(group_index, weight), ...]}
    }
    
    try:
        totvert = mesh_block.get(b'totvert', default=0)
        if totvert == 0:
            return vertex_groups
        
        # Extract vertex group names
        defbase_first = 0
        try:
            mesh_struct = mesh_block.dna_type
            for field in mesh_struct.fields:
                if field.name.name_only == b'vertex_group_names':
                    import os
                    bf.fileobj.seek(mesh_block.file_offset + field.offset, os.SEEK_SET)
                    endian = bf.header.endian
                    ps = bf.header.pointer_size
                    defbase_first = endian.read_pointer(bf.fileobj, ps)
                    break
        except:
            pass
        
        # Read vertex group names
        if defbase_first != 0:
            current_ptr = defbase_first
            group_index = 0
            
            while current_ptr != 0:
                try:
                    defgroup_block = bf.dereference_pointer(current_ptr)
                    if not defgroup_block:
                        break
                    
                    group_name = defgroup_block.get(b'name', as_str=True, default=f"Group_{group_index}")
                    vertex_groups['groups'].append(group_name)
                    group_index += 1
                    current_ptr = defgroup_block.get(b'next', default=0)
                except:
                    break
        
        # Extract vertex weights from vdata layers
        vdata_layers = mesh_block.get((b'vdata', b'layers'), default=0)
        vdata_totlayer = mesh_block.get((b'vdata', b'totlayer'), default=0)
        
        if vdata_layers != 0 and vdata_totlayer > 0:
            layers_block = bf.dereference_pointer(vdata_layers)
            if layers_block:
                # Check each layer for MDeformVert data
                for layer_idx in range(vdata_totlayer):
                    try:
                        data_ptr = layers_block.get(b'data', array_index=layer_idx, default=0)
                        
                        if data_ptr != 0:
                            dvert_block = bf.dereference_pointer(data_ptr)
                            
                            # Check if this is MDeformVert
                            if dvert_block and dvert_block.dna_type_name == "MDeformVert":
                                # Extract weights
                                for vert_index in range(min(totvert, dvert_block.count)):
                                    try:
                                        totweight = dvert_block.get(b'totweight', array_index=vert_index, default=0)
                                        
                                        if totweight > 0:
                                            dw_ptr = dvert_block.get(b'dw', array_index=vert_index, default=0)
                                            
                                            if dw_ptr != 0:
                                                vertex_weights = []
                                                dw_block = bf.dereference_pointer(dw_ptr)
                                                
                                                if dw_block:
                                                    for weight_index in range(totweight):
                                                        try:
                                                            def_nr = dw_block.get(b'def_nr', array_index=weight_index, default=-1)
                                                            weight = dw_block.get(b'weight', array_index=weight_index, default=0.0)
                                                            
                                                            if def_nr >= 0 and weight > 0.0:
                                                                vertex_weights.append((def_nr, weight))
                                                        except:
                                                            continue
                                                
                                                if vertex_weights:
                                                    vertex_groups['weights'][vert_index] = vertex_weights
                                    except:
                                        continue
                                break
                    except:
                        continue
    
    except Exception as e:
        print(f"        Error extracting vertex groups: {e}")
    
    return vertex_groups


def apply_skin_weights_to_maya(maya_mesh, armature_name, vertex_groups):
    """Apply vertex weights to a Maya mesh using smooth bind."""
    if not vertex_groups['groups']:
        return None
    
    # Map vertex groups to Maya joints
    joints_to_bind = []
    group_to_joint_map = {}
    
    for group_index, group_name in enumerate(vertex_groups['groups']):
        maya_joint_name = group_name.replace('.', '_').replace(' ', '_')
        
        if cmds.objExists(maya_joint_name):
            joints_to_bind.append(maya_joint_name)
            group_to_joint_map[group_index] = maya_joint_name
    
    if not joints_to_bind:
        print(f"        ⚠ No matching joints found")
        return None
    
    try:
        # Create skin cluster
        skin_cluster = cmds.skinCluster(
            joints_to_bind,
            maya_mesh,
            name=f"{maya_mesh}_skinCluster",
            tsb=True,
            bindMethod=0,
            normalizeWeights=1,
            maximumInfluences=8,
            obeyMaxInfluences=False
        )[0]
        
        # Get influence mapping
        influences = cmds.skinCluster(skin_cluster, query=True, influence=True)
        joint_to_influence_index = {inf: idx for idx, inf in enumerate(influences)}
        
        # Set vertex weights
        vertex_count = cmds.polyEvaluate(maya_mesh, vertex=True)
        vertices_set = 0
        
        for vert_index, weights in vertex_groups['weights'].items():
            if vert_index >= vertex_count:
                continue
            
            transform_value = []
            for group_index, weight in weights:
                if group_index in group_to_joint_map:
                    joint_name = group_to_joint_map[group_index]
                    if joint_name in joint_to_influence_index:
                        transform_value.append((joint_name, weight))
            
            if transform_value:
                try:
                    cmds.skinPercent(
                        skin_cluster,
                        f"{maya_mesh}.vtx[{vert_index}]",
                        transformValue=transform_value,
                        normalize=True
                    )
                    vertices_set += 1
                except:
                    pass
        
        print(f"        ✓ Skinned: {vertices_set} vertices, {len(joints_to_bind)} joints")
        return skin_cluster
    
    except Exception as e:
        print(f"        ✗ Skinning failed: {e}")
        return None


def extract_and_apply_skinning(mesh_block, maya_mesh, armature_name, bf):
    """Extract vertex groups from Blender and apply to Maya mesh."""
    
    if not armature_name:
        print(f"      ⓘ Skipped: No armature created yet")
        return None
    
    vertex_groups = extract_vertex_groups(mesh_block, bf)
    
    if not vertex_groups['groups']:
        print(f"      ⓘ Skipped: No vertex groups")
        return None
    
    if not vertex_groups['weights']:
        print(f"      ⓘ Skipped: No weights assigned")
        return None
    
    print(f"      Skinning: {len(vertex_groups['groups'])} groups, {len(vertex_groups['weights'])} weighted verts")
    return apply_skin_weights_to_maya(maya_mesh, armature_name, vertex_groups)

# ------------------------------------------------------------
# Generate nurbs controller in maya
# ------------------------------------------------------------

def get_datablock_name(block):
    """Extract the display name from any ID datablock."""
    try:
        full_name = block.get((b'id', b'name'), as_str=True, default="<unnamed>")
        if not full_name or len(full_name) <= 2:
            return "<empty>"
        return full_name[2:]
    except Exception as e:
        return f"<error: {e}>"


def create_all_controllers(blend_file):
    """Create controllers for all bones with custom shapes."""
    
    blend_path = pathlib.Path(blend_file)
    bone_to_controller = {}
    bone_parents = {}
    
    with BlendFile(blend_path) as bf:
        # Find armature
        object_blocks = bf.find_blocks_from_code(b'OB')
        
        armature_obj = None
        for obj_block in object_blocks:
            obj_type_id = obj_block.get(b'type', default=-1)
            if obj_type_id == 25:  # ARMATURE
                armature_obj = obj_block
                break
        
        if not armature_obj:
            return
        
        # Get pose data
        pose_ptr = armature_obj.get(b'pose', default=0)
        if pose_ptr == 0:
            return
        
        pose_block = bf.dereference_pointer(pose_ptr)
        if not pose_block:
            return
        
        # Get chanbase
        chanbase_first = 0
        pose_struct = pose_block.dna_type
        for field in pose_struct.fields:
            if field.name.name_only == b'chanbase':
                import os
                bf.fileobj.seek(pose_block.file_offset + field.offset, os.SEEK_SET)
                endian = bf.header.endian
                ps = bf.header.pointer_size
                chanbase_first = endian.read_pointer(bf.fileobj, ps)
                break
        
        if chanbase_first == 0:
            return
        
        # Collect all bones with custom shapes
        bones_with_shapes = []
        current_pchan = chanbase_first
        seen_pchans = set()
        
        while current_pchan != 0 and current_pchan not in seen_pchans:
            seen_pchans.add(current_pchan)
            
            try:
                pchan_block = bf.dereference_pointer(current_pchan)
                if not pchan_block:
                    break
                
                bone_name = pchan_block.get(b'name', as_str=True, default="")
                custom_shape_ptr = pchan_block.get(b'custom', default=0)
                
                if custom_shape_ptr != 0:
                    bones_with_shapes.append((bone_name, custom_shape_ptr))
                
                current_pchan = pchan_block.get(b'next', default=0)
            except:
                break
        
        # Create controllers
        for bone_name, custom_shape_ptr in bones_with_shapes:
            maya_bone_name = bone_name.replace('.', '_').replace(' ', '_').replace(':', '_')
            
            # Check if bone exists in Maya
            if not cmds.objExists(maya_bone_name):
                continue
            
            # Get custom shape object
            try:
                shape_obj_block = bf.dereference_pointer(custom_shape_ptr)
                if not shape_obj_block:
                    continue
                
                shape_name = get_datablock_name(shape_obj_block)
                maya_shape_name = shape_name.replace('.', '_').replace(' ', '_').replace(':', '_')
                
                if not cmds.objExists(maya_shape_name):
                    continue
                
                # Check if it's a curve or mesh
                shape_nodes = cmds.listRelatives(maya_shape_name, shapes=True, fullPath=True) or []
                if not shape_nodes:
                    continue
                
                shape_node = shape_nodes[0]
                maya_node_type = cmds.nodeType(shape_node)
                
                controller_curve = None
                
                # Handle curve
                if maya_node_type == 'nurbsCurve':
                    dup = cmds.duplicate(shape_node, returnRootsOnly=False)[0]
                    dup_shapes = cmds.listRelatives(dup, shapes=True, fullPath=True) or []
                    
                    if dup_shapes:
                        dup_shape = dup_shapes[0]
                        cmds.parent(dup_shape, maya_bone_name, shape=True, relative=True)
                        cmds.delete(dup)
                        
                        try:
                            cmds.rename(dup_shape, f"{maya_bone_name}Shape")
                        except:
                            pass
                        
                        cmds.setAttr(f"{maya_shape_name}.visibility", 0)
                        controller_curve = maya_shape_name
                
                # Handle mesh
                elif maya_node_type == 'mesh':
                    num_verts = cmds.polyEvaluate(maya_shape_name, vertex=True)
                    if num_verts == 0:
                        continue
                    
                    points = []
                    for i in range(num_verts):
                        pos = cmds.xform(f"{maya_shape_name}.vtx[{i}]", q=True, translation=True, worldSpace=True)
                        points.append(pos)
                    
                    converted_curve = cmds.curve(degree=1, point=points, name=f"{maya_shape_name}_curve")
                    
                    curve_shapes = cmds.listRelatives(converted_curve, shapes=True, fullPath=True) or []
                    if curve_shapes:
                        curve_shape = curve_shapes[0]
                        dup = cmds.duplicate(curve_shape, returnRootsOnly=False)[0]
                        dup_shapes = cmds.listRelatives(dup, shapes=True, fullPath=True) or []
                        
                        if dup_shapes:
                            dup_shape = dup_shapes[0]
                            cmds.parent(dup_shape, maya_bone_name, shape=True, relative=True)
                            cmds.delete(dup)
                            
                            try:
                                cmds.rename(dup_shape, f"{maya_bone_name}Shape")
                            except:
                                pass
                    
                    cmds.setAttr(f"{maya_shape_name}.visibility", 0)
                    controller_curve = converted_curve
                
                if not controller_curve:
                    continue
                
                # Create controller copy
                controller_name = f"{bone_name}_ctrl"
                controller = cmds.duplicate(controller_curve, name=controller_name)[0]
                
                # Match controller transform to joint
                joint_pos = cmds.xform(maya_bone_name, q=True, translation=True, worldSpace=True)
                joint_rot = cmds.xform(maya_bone_name, q=True, rotation=True, worldSpace=True)
                
                cmds.xform(controller, translation=joint_pos, worldSpace=True)
                cmds.xform(controller, rotation=joint_rot, worldSpace=True)
                
                # Add to controllers set
                controllers_set = "controllers"
                if not cmds.objExists(controllers_set):
                    cmds.sets(name=controllers_set, empty=True)
                cmds.sets(controller, add=controllers_set)
                
                bone_to_controller[bone_name] = controller
                
                # Store parent relationship
                joint_parent = cmds.listRelatives(maya_bone_name, parent=True, fullPath=True)
                if joint_parent:
                    parent_maya_name = joint_parent[0].split('|')[-1]
                    bone_parents[bone_name] = parent_maya_name
                
            except Exception as e:
                continue
        
        # Create reverse mapping: Maya joint name → Blender bone name
        maya_to_bone = {}
        for bone_name in bone_to_controller.keys():
            maya_name = bone_name.replace('.', '_').replace(' ', '_').replace(':', '_')
            maya_to_bone[maya_name] = bone_name
        
        # Build controller hierarchy
        for bone_name, controller in bone_to_controller.items():
            if bone_name in bone_parents:
                parent_maya_name = bone_parents[bone_name]
                if parent_maya_name in maya_to_bone:
                    parent_bone_name = maya_to_bone[parent_maya_name]
                    if parent_bone_name in bone_to_controller:
                        parent_controller = bone_to_controller[parent_bone_name]
                        try:
                            cmds.parent(controller, parent_controller)
                        except:
                            pass
        
        # Constrain joints to controllers
        for bone_name, controller in bone_to_controller.items():
            maya_bone_name = bone_name.replace('.', '_').replace(' ', '_').replace(':', '_')
            if cmds.objExists(maya_bone_name):
                try:
                    cmds.parentConstraint(controller, maya_bone_name, maintainOffset=False)
                except:
                    pass


def get_custom_bone_transforms(blend_file):
    """Extract custom bone transforms from Blender file.
    Returns dict: {bone_name: {'scale': (x,y,z), 'rotation': (x,y,z), 'location': (x,y,z)}}
    """
    
    blend_path = pathlib.Path(blend_file)
    bone_transforms = {}
    
    with BlendFile(blend_path) as bf:
        # Find armature
        object_blocks = bf.find_blocks_from_code(b'OB')
        
        armature_obj = None
        for obj_block in object_blocks:
            obj_type_id = obj_block.get(b'type', default=-1)
            if obj_type_id == 25:  # ARMATURE
                armature_obj = obj_block
                break
        
        if not armature_obj:
            return bone_transforms
        
        # Get pose data
        pose_ptr = armature_obj.get(b'pose', default=0)
        if pose_ptr == 0:
            return bone_transforms
        
        pose_block = bf.dereference_pointer(pose_ptr)
        if not pose_block:
            return bone_transforms
        
        # Get chanbase
        chanbase_first = 0
        pose_struct = pose_block.dna_type
        for field in pose_struct.fields:
            if field.name.name_only == b'chanbase':
                import os
                bf.fileobj.seek(pose_block.file_offset + field.offset, os.SEEK_SET)
                endian = bf.header.endian
                ps = bf.header.pointer_size
                chanbase_first = endian.read_pointer(bf.fileobj, ps)
                break
        
        if chanbase_first == 0:
            return bone_transforms
        
        # Iterate through pose channels
        current_pchan = chanbase_first
        seen_pchans = set()
        
        while current_pchan != 0 and current_pchan not in seen_pchans:
            seen_pchans.add(current_pchan)
            
            try:
                pchan_block = bf.dereference_pointer(current_pchan)
                if not pchan_block:
                    break
                
                bone_name = pchan_block.get(b'name', as_str=True, default="")
                custom_shape_ptr = pchan_block.get(b'custom', default=0)
                
                # Only process bones with custom shapes
                if custom_shape_ptr != 0:
                    # Get transform data
                    custom_scale_raw = pchan_block.get(b'custom_scale', default=None)
                    custom_scale_xyz = pchan_block.get(b'custom_scale_xyz', default=None)
                    custom_translation_raw = pchan_block.get(b'custom_translation', default=None)
                    custom_rotation_euler_raw = pchan_block.get(b'custom_rotation_euler', default=None)
                    
                    # Use whichever field exists
                    if custom_scale_xyz is not None:
                        custom_scale_raw = custom_scale_xyz
                    elif custom_scale_raw is None:
                        custom_scale_raw = 1.0
                    
                    if custom_translation_raw is None:
                        custom_translation_raw = [0, 0, 0]
                        
                    if custom_rotation_euler_raw is None:
                        custom_rotation_euler_raw = [0, 0, 0]
                    
                    # Handle custom_scale - might be float (uniform) or list
                    if isinstance(custom_scale_raw, (list, tuple)):
                        custom_scale = custom_scale_raw
                    else:
                        custom_scale = [custom_scale_raw, custom_scale_raw, custom_scale_raw]
                    
                    # Handle translation
                    if isinstance(custom_translation_raw, (list, tuple)):
                        custom_translation = custom_translation_raw
                    else:
                        custom_translation = [0, 0, 0]
                    
                    # Handle rotation
                    if isinstance(custom_rotation_euler_raw, (list, tuple)):
                        custom_rotation_euler = custom_rotation_euler_raw
                    else:
                        custom_rotation_euler = [0, 0, 0]
                    
                    # Convert from Blender coords to Maya coords
                    # Blender: X right, Y forward, Z up -> Maya: X right, Y up, Z forward
                    final_loc_maya = (custom_translation[0], custom_translation[2], -custom_translation[1])
                    final_rot_maya = (custom_rotation_euler[0], custom_rotation_euler[2], -custom_rotation_euler[1])
                    final_scale_maya = (custom_scale[0], custom_scale[2], custom_scale[1])
                    
                    bone_transforms[bone_name] = {
                        'scale': final_scale_maya,
                        'rotation': final_rot_maya,
                        'location': final_loc_maya
                    }
                    
                    # Print only spine bones
                    if 'spine' in bone_name.lower():
                        print(f"{bone_name}:")
                        print(f"  Scale: {final_scale_maya}")
                        print(f"  Rotation: {final_rot_maya}")
                        print(f"  Location: {final_loc_maya}")
                
                current_pchan = pchan_block.get(b'next', default=0)
            except:
                break
    
    return bone_transforms

def build_bone_shape_mapping(blend_file):
    """Build global mapping of bone names to their custom shape object names."""
    global BONE_TO_SHAPE_OBJECT
    
    blend_path = pathlib.Path(blend_file)
    
    with BlendFile(blend_path) as bf:
        # Find armature
        object_blocks = bf.find_blocks_from_code(b'OB')
        
        armature_obj = None
        for obj_block in object_blocks:
            obj_type_id = obj_block.get(b'type', default=-1)
            if obj_type_id == 25:  # ARMATURE
                armature_obj = obj_block
                break
        
        if not armature_obj:
            return
        
        # Get pose data
        pose_ptr = armature_obj.get(b'pose', default=0)
        if pose_ptr == 0:
            return
        
        pose_block = bf.dereference_pointer(pose_ptr)
        if not pose_block:
            return
        
        # Get chanbase
        chanbase_first = 0
        pose_struct = pose_block.dna_type
        for field in pose_struct.fields:
            if field.name.name_only == b'chanbase':
                import os
                bf.fileobj.seek(pose_block.file_offset + field.offset, os.SEEK_SET)
                endian = bf.header.endian
                ps = bf.header.pointer_size
                chanbase_first = endian.read_pointer(bf.fileobj, ps)
                break
        
        if chanbase_first == 0:
            return
        
        # Iterate through all pose channels
        current_pchan = chanbase_first
        seen_pchans = set()
        
        while current_pchan != 0 and current_pchan not in seen_pchans:
            seen_pchans.add(current_pchan)
            
            try:
                pchan_block = bf.dereference_pointer(current_pchan)
                if not pchan_block:
                    break
                
                bone_name = pchan_block.get(b'name', as_str=True, default="")
                custom_shape_ptr = pchan_block.get(b'custom', default=0)
                
                if custom_shape_ptr != 0:
                    # Get the custom shape object name
                    shape_obj_block = bf.dereference_pointer(custom_shape_ptr)
                    if shape_obj_block:
                        shape_name = get_datablock_name(shape_obj_block)
                        BONE_TO_SHAPE_OBJECT[bone_name] = shape_name
                
                current_pchan = pchan_block.get(b'next', default=0)
                
            except:
                break

def get_bone_shape_transforms(bone_name):
    """Get the transform data for a bone's custom shape object.
    
    Args:
        bone_name: Blender bone name (e.g. "c_spine_01.x")
        
    Returns:
        dict with 'location', 'rotation', 'scale' if bone has custom shape, None otherwise
    """
    global BLENDER_OBJECT_TRANSFORMS, BONE_TO_SHAPE_OBJECT
    
    # Look up which shape object this bone uses
    shape_name = BONE_TO_SHAPE_OBJECT.get(bone_name, None)
    
    if not shape_name:
        return None
    
    # Look up the shape object's transforms
    return BLENDER_OBJECT_TRANSFORMS.get(shape_name, None)


def apply_transforms_to_controllers(bone_transforms, blend_file):
    """Apply transforms to Maya controllers.
    
    Args:
        bone_transforms: dict from get_custom_bone_transforms()
    """
    
    for bone_name, transforms in bone_transforms.items():
        # Convert bone name to Maya controller name
        controller_name = f"{bone_name}_ctrl".replace('.', '_').replace(' ', '_').replace(':', '_')
        
        # Check if controller exists
        if not cmds.objExists(controller_name):
            continue
        
        # Get transforms
        scale = transforms['scale']
        rotation = transforms['rotation']
        location = transforms['location']
        
        # Get joint name
        maya_bone_name = bone_name.replace('.', '_').replace(' ', '_').replace(':', '_')

        cs_transforms = get_bone_shape_transforms(bone_name)  # Remove blend_file argument

        import math
        cs_location = cs_transforms['location']
        cs_rotation = cs_transforms['rotation']
        cs_rotation = [math.degrees(cs_rotation[0]),math.degrees(cs_rotation[1]),math.degrees(cs_rotation[2])]
        cs_scale = cs_transforms['scale']
        
        
        if not cmds.objExists(maya_bone_name):
            continue
        
        # Get joint world transform
        joint_pos = cmds.xform(maya_bone_name, q=True, translation=True, worldSpace=True)
        joint_rot = cmds.xform(maya_bone_name, q=True, rotation=True, worldSpace=True)
        
        # FORCE scale the controller CVs
        cmds.select(controller_name, replace=True)
        cmds.scale(scale[0], scale[1], scale[2], relative=True, objectSpace=True)
        cmds.select(clear=True)
        
        # FORCE set position (joint position + location offset)
        final_pos = (
            joint_pos[0] + location[0], #+ cs_location[0],
            joint_pos[1] + location[1], #+ cs_location[1],
            joint_pos[2] + location[2] #+ cs_location[2]
        )
        cmds.move(final_pos[0], final_pos[1], final_pos[2], controller_name, absolute=True, worldSpace=True)
        
        # FORCE set rotation (joint rotation + rotation offset)
        final_rot = (
            joint_rot[0] + rotation[0], #+ cs_rotation[0],
            joint_rot[1] + rotation[1], #+ cs_rotation[1],
            joint_rot[2] + rotation[2] #+ cs_rotation[2]
        )
        cmds.rotate(final_rot[0], final_rot[1], final_rot[2], controller_name, absolute=True, worldSpace=True)
        
        # FORCE visibility on
        cmds.setAttr(f"{controller_name}.visibility", 1)
        cmds.setAttr(f"{controller_name}.overrideEnabled", 1)
        cmds.setAttr(f"{controller_name}.overrideDisplayType", 0)
# ============================================================
# Import objects
# ============================================================

def import_all_objects(filepath):
    """Import all objects from a Blender file with proper skinning."""
    print("\n" + "="*70)
    print("BLENDER → MAYA SCENE IMPORTER")
    print(f"File: {filepath}")
    print("="*70)
    
    created_objects = {}
    object_data = {}
    armature_name = None
    mesh_blocks_to_skin = []  # NEW: Store mesh data for later skinning
    skinned_meshes = []
    skipped_meshes = []
    
    try:
        blend_path = pathlib.Path(filepath)
        
        with BlendFile(blend_path) as bf:
            object_blocks = bf.find_blocks_from_code(b'OB')
            
            if not object_blocks:
                print("\nNo objects found.")
                return
            
            print(f"\nFound {len(object_blocks)} object(s)")
            
            # FIRST PASS: Create all objects (including armature)
            for i, obj_block in enumerate(object_blocks):
                obj_name = get_datablock_name(obj_block)
                obj_type_id = obj_block.get(b'type', default=-1)
                obj_type = OBJECT_TYPES.get(obj_type_id, f'UNKNOWN({obj_type_id})')
                
                print(f"\n[{i+1}/{len(object_blocks)}] {obj_name} ({obj_type})")
                
                transform_data = get_object_transform(obj_block)
                parent_ptr = obj_block.get(b'parent', default=0)
                
                object_data[obj_block.addr_old] = {
                    'name': obj_name,
                    'type': obj_type,
                    'parent_ptr': parent_ptr,
                    'transform': transform_data,
                    'maya_node': None
                }
                
                maya_node = None
                
                # Create based on type
                if obj_type == 'EMPTY':
                    maya_node = create_maya_empty(obj_name)
                
                elif obj_type == 'MESH':
                    data_ptr = obj_block.get(b'data', default=0)
                    if data_ptr != 0:
                        mesh_block = bf.dereference_pointer(data_ptr)
                        if mesh_block:
                            mesh_data = extract_mesh_data(mesh_block, bf)
                            vert_count = len(mesh_data['vertices'])
                            face_count = len(mesh_data['faces'])
                            edge_count = len(mesh_data['edges'])
                            
                            if vert_count > 0:
                                allow_wireframe = (face_count == 0 and edge_count > 0)
                                maya_node = create_maya_mesh(obj_name, mesh_data, allow_no_faces=allow_wireframe)
                                
                                if maya_node:
                                    if face_count > 0:
                                        print(f"      ✓ Mesh: {vert_count} verts, {face_count} faces")
                                        # Store mesh info for later skinning instead of skinning now
                                        mesh_blocks_to_skin.append({
                                            'mesh_block': mesh_block,
                                            'maya_node': maya_node,
                                            'obj_name': obj_name
                                        })
                                    else:
                                        print(f"      ✓ Wireframe: {vert_count} verts, {edge_count} edges")
                
                elif obj_type == 'CURVE':
                    data_ptr = obj_block.get(b'data', default=0)
                    if data_ptr != 0:
                        curve_block = bf.dereference_pointer(data_ptr)
                        if curve_block:
                            maya_node = create_maya_curve(obj_name, curve_block, bf)
                
                elif obj_type == 'CAMERA':
                    maya_node = create_maya_camera(obj_name)
                
                elif obj_type == 'LAMP':
                    maya_node = create_maya_light(obj_name)
                
                elif obj_type == 'ARMATURE':
                    data_ptr = obj_block.get(b'data', default=0)
                    if data_ptr != 0:
                        armature_block = bf.dereference_pointer(data_ptr)
                        if armature_block:
                            armature_data = extract_armature_data(armature_block, bf, obj_block)
                            if armature_data['bones']:
                                maya_node = create_maya_skeleton(obj_name, armature_data)
                                if maya_node:
                                    armature_name = maya_node
                                    print(f"      ✓ Armature: {maya_node}")
                
                if maya_node:
                    object_data[obj_block.addr_old]['maya_node'] = maya_node
                    created_objects[obj_block.addr_old] = maya_node
                    
                    # Apply transform (skip for armatures)
                    if obj_type != 'ARMATURE':
                        try:
                            loc = transform_data['location']
                            rot = transform_data['rotation']
                            scale = transform_data['scale']
                            apply_object_transforms(maya_node, loc, rot, scale)
                        except:
                            print(f"      ⚠ Failed to apply transform to {maya_node}: {e}")
            
            # SECOND PASS: Apply skinning (now that armature definitely exists)
            if armature_name and mesh_blocks_to_skin:
                print("\n" + "="*70)
                print("Applying skinning...")
                print("="*70)
                
                for mesh_info in mesh_blocks_to_skin:
                    mesh_block = mesh_info['mesh_block']
                    maya_node = mesh_info['maya_node']
                    obj_name = mesh_info['obj_name']
                    
                    skin_result = extract_and_apply_skinning(mesh_block, maya_node, armature_name, bf)
                    if skin_result:
                        skinned_meshes.append(obj_name)
                    else:
                        skipped_meshes.append(obj_name)
            else:
                # No armature - mark all meshes as skipped
                for mesh_info in mesh_blocks_to_skin:
                    skipped_meshes.append(mesh_info['obj_name'])
            
            # THIRD PASS: Build hierarchy
            print("\n" + "="*70)
            print("Building object hierarchy...")
            print("="*70)
            
            for addr, obj_info in object_data.items():
                if obj_info['maya_node'] and obj_info['parent_ptr'] != 0:
                    parent_info = object_data.get(obj_info['parent_ptr'])
                    if parent_info and parent_info['maya_node']:
                        try:
                            cmds.parent(obj_info['maya_node'], parent_info['maya_node'])
                            print(f"  {obj_info['name']} → {parent_info['name']}")
                        except:
                            pass
            
            # FOURTH PASS: Create collections
            collections = extract_collections(bf)
            if collections:
                create_maya_sets(collections, object_data)
    
    except Exception as e:
        print(f"\n!!! ERROR: {e}")
        import traceback
        traceback.print_exc()
    
    # Final summary
    print("\n" + "="*70)
    print(f"Import complete. Created {len(created_objects)} object(s).")
    
    if skinned_meshes or skipped_meshes:
        print(f"\nSkinning Summary:")
        print(f"  ✓ Skinned: {len(skinned_meshes)} meshes")
        if skinned_meshes and len(skinned_meshes) <= 10:
            for mesh in skinned_meshes:
                print(f"      {mesh}")
        
        print(f"  ⓘ Skipped: {len(skipped_meshes)} meshes")
        if skipped_meshes and len(skipped_meshes) <= 10:
            for mesh in skipped_meshes:
                print(f"      {mesh}")
    
    print("="*70 + "\n")
    
    return created_objects