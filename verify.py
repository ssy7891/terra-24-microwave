"""Run from the folder containing Terra24.blend using Blender 5.2.1 or newer.
blender -b --factory-startup --disable-autoexec Terra24.blend --python-exit-code 17 -P verify.py
No networking, no external modules, no file changes.
"""
import bpy,bmesh,math,json,sys
from collections import Counter
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
scene=bpy.context.scene
O=bpy.data.objects
c=O['TERRA | ADJUST HERE']
props=sorted(c.keys())
assert len(props)==8
original=[float(c[key]) for key in props]
base=[0.,20.,150.,32.,13.,1.,0.,0.]
stats={'version':bpy.app.version_string}
def apply(**kwargs):
    for i,k in enumerate(props):c[k]=float(kwargs.get('p'+str(i+1),base[i]))
    c.update_tag();bpy.context.view_layer.update()
def vec(name):return O[name].matrix_world.translation.copy()
def close(a,b,eps=2e-6):return abs(a-b)<=eps
def form(ob):
    dg=bpy.context.evaluated_depsgraph_get()
    e=ob.evaluated_get(dg);m=e.to_mesh()
    bm=bmesh.new();bm.from_mesh(m);bm.transform(e.matrix_world)
    e.to_mesh_clear(); bm.normal_update()
    return bm
def as_bvh(name):
    bm=form(O[name]);t=BVHTree.FromBMesh(bm);bm.free();return t
def read_display():
    digits=('abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg')
    result=''
    for i in range(1,5):
        pattern=''.join(key for key in 'abcdefg' if vec('LCD '+str(i)+key+' | segment').y<-.20664)
        assert pattern in digits, (i,pattern)
        result+=str(digits.index(pattern))
    return result[:2]+':'+result[2:]
def test():
    apply()
    study=[o for o in scene.objects if o.type=='MESH' and not o.name.startswith(('Stage','CUT |'))]
    stats['mesh_objects']=len(study)
    stats['editable_type_objects']=sum(o.type=='FONT' for o in scene.objects)
    stats['modifiers']=dict(Counter(m.type for o in study+[O['CUT | slot master']] for m in o.modifiers))
    stats['materials']=len({s.material.name for o in study for s in o.material_slots if s.material})
    assert stats['modifiers']['ARRAY']>=6 and stats['modifiers']['BOOLEAN']==1 and stats['modifiers']['BEVEL']>50
    ids=list(scene.objects)+[O['Inside | lamp'].data,bpy.data.materials['19 | Frosted diffuser'].node_tree]
    ds=[d for o in ids if o.animation_data for d in o.animation_data.drivers]
    assert all(d.is_valid and d.driver.is_simple_expression for d in ds)
    assert all(v.targets[0].id==c for d in ds for v in d.driver.variables)
    stats['drivers']=len(ds)
    assert len(ds)==36, len(ds)
    stats['external_references']=len(bpy.utils.blend_paths(packed=False))
    assert stats['external_references']==0 and not bpy.data.libraries
    assert not any(t.use_module for t in bpy.data.texts)
    assert not any(i.source in ('FILE','MOVIE','SEQUENCE','TILED') and not i.packed_file for i in bpy.data.images)
    assert not bpy.data.actions
    stats['geometry']={}
    world=[];foot=[];issues=[];tris=0
    for o in study:
        bm=form(o)
        world.extend([v.co.copy() for v in bm.verts])
        if o.name in ('Foot LF','Foot LB','Foot RF','Foot RB'):foot.append(min(v.co.z for v in bm.verts))
        tris+=sum(len(f.verts)-2 for f in bm.faces)
        faults=[sum(not e.is_manifold for e in bm.edges),sum(not e.is_contiguous for e in bm.edges),sum(e.calc_length()<1e-8 for e in bm.edges),sum(f.calc_area()<1e-13 for f in bm.faces)]
        if any(faults):issues.append([o.name]+faults)
        bm.free()
    stats['geometry']={'triangles':tris,'topology_issues':issues,'foot_count':len(foot),'min_z_mm':round(min(v.z for v in world)*1000,4),'closed_dimensions_mm':[round((max(v[i] for v in world)-min(v[i] for v in world))*1000,3) for i in range(3)]}
    assert not issues,issues[:6]
    assert len(foot)==4 and max(abs(v) for v in foot)<.00002
    # Hinge: check a point on the grip, fixed case, six pairs of moving and stationary bodies.
    grip=vec('Pull | satin grip');axis=vec('01 | swing pivot');bezel=vec('Console | insert')
    fixed={s:as_bvh(s) for s in ('Console | insert','Cavity | faceplate','Case | rolled hood')}
    stats['door_checks']=[]
    for a in (0,1,5,15,35,60,90,100,106):
        apply(p1=a)
        expected=axis+Matrix.Rotation(-math.radians(a),3,'Z')@(grip-axis)
        assert (vec('Pull | satin grip')-expected).length<.000005, ('hinge',a)
        assert (vec('Console | insert')-bezel).length<.000002
        hits=[]
        for name in ('Door | enamel wrap','Door | inside mask'):
            tr=as_bvh(name)
            for right,hull in fixed.items():
                if tr.overlap(hull):hits.append((name,right))
        assert not hits,(a,hits)
        assert close(O['Inside | lamp'].data.energy,.04+.88*min(a/12,1))
        stats['door_checks'].append([a,6,len(hits)])
    apply(p1=90,p6=0)
    assert close(O['Inside | lamp'].data.energy,0)
    apply()
    origin=vec('02 08 | platter spindle');mark=vec('Glass | witness mark')
    tr=vec('Turntable | wheel track');dial=vec('04 | rotary encoder');idx=vec('Dial | pointer')
    for a in (-180,0,95,180):
        for d in (0,19,26):
            apply(p2=a,p8=d)
            pred=origin+Vector((0,0,d/1000))+Matrix.Rotation(math.radians(a-20),3,'Z')@(mark-origin)
            assert (vec('Glass | witness mark')-pred).length<.000005
            assert (vec('Turntable | wheel track')-tr).length<.000002
    stats['turntable_combinations']=12
    for a in (-142,-57,0,142):
        apply(p4=a)
        pred=dial+Matrix.Rotation(math.radians(a-32),3,'Y')@(idx-dial)
        assert (vec('Dial | pointer')-pred).length<.000003
    stats['dial_angles']=[-142,-57,0,142]
    # A ray through the outer 6 mm of the actual evaluated shell must pass a slot, not merely hit a dark mark.
    stats['real_openings']={}
    for count in (7,11,13,16,17):
        apply(p5=count)
        hood=as_bvh('Case | rolled hood')
        holes=0
        for index in range(18):
            pos=Vector((.275,-.033+.0105*index,.182))
            no_hit=hood.ray_cast(pos,Vector((-1,0,0)),.024)[0] is None
            assert no_hit==(index<count),(count,index)
            holes+=int(no_hit)
            mid=pos+Vector((0,.00525,0))
            assert hood.ray_cast(mid,Vector((-1,0,0)),.024)[0] is not None
        stats['real_openings'][str(count)]=holes
    apply()
    start=vec('Key | START');stop=vec('Key | STOP')
    for travel in (0,1,2):
        apply(p7=travel)
        assert close(vec('Key | START').y-start.y,travel*.001)
        assert (vec('Key | STOP')-stop).length<.000002
    stats['button_travel_mm']=[0,1,2]
    stats['time_examples']={}
    for s in [0,1,8,9,10,12,14,18,47,52,59,60,61,90,150,239,359,420,491,555,599,600,754,1259,1678,2282,2876,3204,3540,3599]:
        apply(p3=s)
        value=read_display()
        assert value==f'{s//60:02d}:{s%60:02d}',(s,value)
        stats['time_examples'][str(s)]=value
    stats['passed']=True
try:
    if '--invert-door' in sys.argv:
        O['01 | swing pivot'].animation_data.drivers.find('rotation_euler',index=2).driver.expression='v * 0.01745329252'
    test()
finally:
    for key,v in zip(props,original):c[key]=v
    c.update_tag();bpy.context.view_layer.update()
    print('TERRA_REPORT='+json.dumps(stats,sort_keys=True),flush=True)

