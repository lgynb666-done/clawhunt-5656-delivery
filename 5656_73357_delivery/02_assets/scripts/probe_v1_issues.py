"""Read-only diagnosis of v1 final blend: contact heights, camera Z, LCD/light state.
Run with a new Blender process on the v1 copy; prints only INS_ lines.
"""
import bpy, json, math, hashlib, sys
from pathlib import Path
from mathutils import Vector
scene=bpy.context.scene
scene.frame_set(1); bpy.context.view_layer.update()
print('INS_BLEND', bpy.data.filepath)
print('INS_CAMERA', scene.camera.name, scene.camera.data.lens, 'sensor',scene.camera.data.sensor_width)

def bounds(objs):
    mn=Vector((1e9,1e9,1e9)); mx=Vector((-1e9,-1e9,-1e9))
    for ob in objs:
        eo=ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        for c in eo.bound_box:
            v=eo.matrix_world @ Vector(c)
            for i in range(3):
                mn[i]=min(mn[i],v[i]); mx[i]=max(mx[i],v[i])
    return [round(x,7) for x in mn],[round(x,7) for x in mx]

feet=[o for o in bpy.data.objects if o.name.startswith('Foot_Rubber_')]
for f in (1,49,102,145,217,246,252,263,268,272,276,278,280,288):
    scene.frame_set(f); bpy.context.view_layer.update()
    root=bpy.data.objects['ROOT_Product_ExplodedRig']
    mn,mx=bounds(feet)
    print('INS_CONTACT',json.dumps({'f':f,'root_z':round(root.matrix_world.translation.z,7),'feet_min_z':mn[2],'feet_max_z':mx[2],'floor_top_z':-0.00005,'clearance_m':round(mn[2]-(-0.00005),7)}))

cam=scene.camera
for f in (1,25,49,86,102,120,132,144,145,150,160,170,180,190,200,210,216,217,225,230,238,250,252,258,263,270,278,283,288):
    scene.frame_set(f); bpy.context.view_layer.update()
    m=cam.matrix_world
    print('INS_CAMZ',f,round(m.translation.x,6),round(m.translation.y,6),round(m.translation.z,6))

print('INS_MATS')
for m in bpy.data.materials:
    if m.node_tree:
        nodes=[n for n in m.node_tree.nodes if n.type in {'BSDF_PRINCIPLED','EMISSION','TRANSPARENT','MIX_SHADER','ADD_SHADER','OUTPUT_MATERIAL','VOLUME_ABSORPTION'}]
        if m.name in ('M_LCD_EMISSION','M_GLASS_TEMP','M_LCD_GLASS'):
            print('INS_MAT',m.name,m.users,'use_fake',m.use_fake_user, 'nodes',[(n.name,n.type) for n in nodes])
            for n in nodes:
                if n.type=='BSDF_PRINCIPLED':
                    keys=['Base Color','Metallic','Roughness','IOR','Alpha','Normal','Emission Color','Emission Strength','Coat Weight','Coat Roughness','Specular IOR Level','Transmission Weight']
                    vals={}
                    for k in keys:
                        if k in n.inputs:
                            s=n.inputs[k]
                            try: v=list(round(x,6) for x in s.default_value) if hasattr(s.default_value,'__len__') else round(float(s.default_value),6)
                            except: v=str(s.default_value)
                            vals[k]={'v':v,'linked':s.is_linked}
                    print('INS_PRINCIPLED',m.name,n.name,json.dumps(vals,ensure_ascii=False))

for name in sorted(o.name for o in bpy.data.objects if o.type=='LIGHT'):
    o=bpy.data.objects[name]; d=o.data
    print('INS_LIGHT',name,'energy',round(d.energy,6),'color',[round(x,4) for x in d.color],'size',[round(d.size,5),round(d.size_y,5)],'diffuse',round(d.diffuse_factor,3),'spec',round(d.specular_factor,3),'visible_camera',getattr(d,'visible_camera',None),'loc1',[round(x,5) for x in o.matrix_world.translation] if scene.frame_current==1 else '')
    ad=o.animation_data
    print('INS_LIGHT_ANIM',name, 'action',ad.action.name if ad and ad.action else None,'drivers',len(ad.drivers) if ad else 0)
    if ad and ad.action:
        # Blender 5 channelbag access via action.layers/strips
        try:
            for layer in ad.action.layers:
                for strip in layer.strips:
                    for slot in ad.action.slots:
                        cb=strip.channelbag(slot)
                        if cb:
                            for fc in cb.fcurves:
                                print('INS_FCURVE',name,fc.data_path,fc.array_index,[(round(k.co[0],3),round(k.co[1],6)) for k in fc.keyframe_points[:9]])
        except Exception as e: print('INS_ANIM_ERR',name,repr(e))

em_mat=bpy.data.materials['M_LCD_EMISSION']; nt=em_mat.node_tree
if nt.animation_data and nt.animation_data.action:
    act=nt.animation_data.action
    print('INS_EMAT_ACTION',act.name)
    for layer in act.layers:
        for strip in layer.strips:
            for slot in act.slots:
                cb=strip.channelbag(slot)
                if cb:
                    for fc in cb.fcurves:
                        print('INS_EMAT_FCURVE',fc.data_path,fc.array_index,'nkeys',len(fc.keyframe_points),'head',[(round(k.co[0],2),round(k.co[1],4)) for k in fc.keyframe_points[:8]],'tail',[(round(k.co[0],2),round(k.co[1],4)) for k in fc.keyframe_points[-8:]])
# Is any material node tree animated?
for m in bpy.data.materials:
    if m.node_tree and m.node_tree.animation_data and m.node_tree.animation_data.action:
        a=m.node_tree.animation_data.action
        print('INS_MATANIM',m.name,a.name,'layers',len(a.layers))
# full bbox of visible product at rest
prod=[o for o in bpy.data.objects if o.type in {'MESH','CURVE'} and o.name!='STUDIO_Seamless_Floor' and not any(c.name.startswith('09_RIGID') for c in o.users_collection)]
for f in (1,252,278,288):
    scene.frame_set(f); bpy.context.view_layer.update()
    print('INS_PRODUCT_BOUNDS',f,bounds(prod))
# glass object geometry material index etc
for nm in ('Glass_Tempered_Top','LCD_Panel','LCD_Digits_68_4','LCD_Unit_KG_Pixels','LCD_Decimal_Point','Housing_ABS_Lower'):
    o=bpy.data.objects.get(nm)
    if not o: continue
    print('INS_OBJ',nm,'loc',[round(x,5) for x in o.matrix_world.translation],'scale',[round(x,4) for x in o.scale],'hide_render',o.hide_render,'mats',[s.material.name if s.material else None for s in o.material_slots])
