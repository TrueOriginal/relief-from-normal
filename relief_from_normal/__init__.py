# SPDX-License-Identifier: GPL-3.0-or-later
"""Relief from Normal — нормал (или карта высот) превращается в выдавленную плоскость-барельеф.

Нормал интегрируется в высоту (Пуассон, только numpy — scipy в Blender нет, см. relief_math.py),
высота пишется в атрибут вершин nt_height, а выдавливает её модификатор Geometry Nodes «NT Relief».
Live Mesh Update: ползунок сдвинул — рельеф пересчитан. Autoupdate Map: файл карты пересохранили
(Photoshop, ComfyUI) — рельеф обновился. Высота считается в разрешении «сетка × 2», а тяжёлые этапы
кэшируются, поэтому ползунки отвечают за доли секунды.
"""
bl_info = {
    'name': 'Relief from Normal',
    'author': 'Claude x User',
    'version': (1, 1, 1),
    'blender': (4, 2, 0),
    'location': '3D View > N-панель > NormalTool',
    'description': 'Нормал или карта высот → плоскость с пропорциями картинки, выдавленная по рельефу',
    'category': 'Add Mesh',
}

import importlib
import os
import sys
import time

import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty, StringProperty

from . import relief_math as rm

ATTR = "nt_height"
GN_NAME = "NT Relief"
DEPTH_SOCKET = "Глубина"
MARK = "nt_relief"  # custom property on relief objects
COMFY_NORMAL = ""

# Fixed sizes, as a share of the picture height (the ComfyUI defaults for a 1816 px tall picture)
FORMS_SIZE = 200 / 1816   # what counts as a "big form"
DETAIL_SIZE = 4 / 1816    # what counts as a "small detail"


def _reload_submodules():
    """Повторное включение аддона должно подхватить свежий код модулей."""
    prefix = __name__ + "."
    for name in list(sys.modules):
        mod = sys.modules[name]
        if name.startswith(prefix) and mod is not None:
            try:
                importlib.reload(mod)
            except Exception:
                pass


# ------------------------------------------------------------------ picture

def _load_pixels(path):
    """-> float32 HxWx4, rows top -> bottom, raw values (Non-Color: no sRGB curve on data maps)."""
    img = bpy.data.images.load(path, check_existing=False)
    try:
        img.colorspace_settings.name = "Non-Color"
        img.reload()
        w, h = img.size
        px = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(px)
    finally:
        bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[::-1]  # Blender stores rows bottom -> top


_size_cache = {}


def _image_size(path):
    """(width, height) from the file header — PNG, TIFF, JPEG — without loading the picture; None if unknown."""
    try:
        stamp = os.path.getmtime(path)
    except OSError:
        return None
    if _size_cache.get(path, (None,))[0] == stamp:
        return _size_cache[path][1]
    size = None
    try:
        with open(path, "rb") as f:
            head = f.read(64 * 1024)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            size = int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
        elif head[:4] in (b"II*\x00", b"MM\x00*"):
            order = "little" if head[:2] == b"II" else "big"
            ifd = int.from_bytes(head[4:8], order)
            with open(path, "rb") as f:
                f.seek(ifd)
                count = int.from_bytes(f.read(2), order)
                entries = f.read(12 * count)
            tags = {}
            for i in range(count):
                e = entries[12 * i:12 * i + 12]
                tag, typ = int.from_bytes(e[0:2], order), int.from_bytes(e[2:4], order)
                tags[tag] = int.from_bytes(e[8:10] if typ == 3 else e[8:12], order)
            if 256 in tags and 257 in tags:
                size = tags[256], tags[257]
        elif head[:2] == b"\xff\xd8":
            i = 2
            while i + 9 < len(head):
                if head[i] != 0xFF:
                    i += 1
                    continue
                marker = head[i + 1]
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                    size = int.from_bytes(head[i + 7:i + 9], "big"), int.from_bytes(head[i + 5:i + 7], "big")
                    break
                i += 2 + int.from_bytes(head[i + 2:i + 4], "big")
    except OSError:
        pass
    _size_cache[path] = (stamp, size)
    return size


def _stamp(path):
    try:
        st = os.stat(path)
        return st.st_mtime, st.st_size
    except OSError:
        return None


def _grid_size(density, W, H):
    if W >= H:
        return density, max(2, round(density * H / W))
    return max(2, round(density * W / H)), density


def _count(n):
    return f"{n / 1e6:.1f} млн" if n >= 1e6 else f"{round(n / 1e3)} тыс."


# ------------------------------------------------------------------ height, in cached stages

_cache = {}


def _height(props):
    """-> (height 0..1 on the mesh grid (ny x nx), natural depth in m, (W, H) of the picture).
    Stages are cached: file -> work-resolution map -> integrated height (DCT) -> sliders."""
    path = bpy.path.abspath(props.map_path)
    stamp = _stamp(path)
    if stamp is None:
        raise FileNotFoundError(f"Нет файла: {path}")
    src_key = (path, stamp, props.source, props.directx)
    if _cache.get("src") != src_key:
        px = _load_pixels(path)
        data = rm.decode(px, props.directx).astype(np.float32) if props.source == 'NORMAL' else px[..., 0].copy()
        _cache.clear()
        _cache.update(src=src_key, data=data)
    data = _cache["data"]
    H, W = data.shape[:2]
    nx, ny = _grid_size(props.density, W, H)

    # work resolution: twice the mesh, never above the picture — sliders stay fast
    k = min(1.0, 2 * max(nx, ny) / max(W, H))
    ww, wh = max(8, round(W * k)), max(8, round(H * k))
    work_key = (src_key, ww, wh)
    if _cache.get("work_key") != work_key:
        work = rm.resize_area(data, ww, wh) if (ww, wh) != (W, H) else data.astype(np.float64)
        if props.source == 'NORMAL':
            work /= np.maximum(np.linalg.norm(work, axis=-1, keepdims=True), 1e-6)
        _cache.update(work_key=work_key, work=work)
    int_key = (work_key, props.soften, props.edges)
    if _cache.get("int") != int_key:
        work = _cache["work"]
        h = rm.integrate(work, 0.05 + 0.85 * props.soften / 100, props.edges / 100 * wh) \
            if props.source == 'NORMAL' else work
        _cache.update(int=int_key, h_dct=rm.dct2(h), w2=rm.freq2(wh, ww))

    aa = 0.5 * (ww - 1) / (nx - 1) if nx < ww else 0.0
    if props.source == 'NORMAL':
        h, rng = rm.finish(_cache["h_dct"], _cache["w2"], FORMS_SIZE * wh, props.forms / 100,
                           props.details / 100 * 5, max(DETAIL_SIZE * wh, 0.5), aa,
                           props.cut_pits, 100 - props.cut_peaks)
        natural = rng / wh * props.size
    else:  # ready height map: only anti-aliasing, values kept as they are
        h, natural = rm.finish(_cache["h_dct"], _cache["w2"], 0, 1, 0, 1, aa, 0, 100)[0], 0.0
    return rm.sample_grid(h, ny, nx), natural, (W, H)


# ------------------------------------------------------------------ geometry

def _build_mesh(name, nx, ny, width, height):
    """Grid nx x ny with UVs (0..1 over the picture), faces facing +Z, row 0 = top of the picture."""
    me = bpy.data.meshes.new(name)
    X, Y = np.meshgrid(np.linspace(-width / 2, width / 2, nx, dtype=np.float32),
                       np.linspace(height / 2, -height / 2, ny, dtype=np.float32))
    me.vertices.add(nx * ny)
    me.vertices.foreach_set("co", np.stack([X.ravel(), Y.ravel(), np.zeros(nx * ny, np.float32)], 1).ravel())
    idx = np.arange(nx * ny, dtype=np.int32).reshape(ny, nx)
    quads = np.stack([idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()], 1)
    nf = len(quads)
    me.loops.add(nf * 4)
    me.loops.foreach_set("vertex_index", quads.ravel())
    me.polygons.add(nf)
    me.polygons.foreach_set("loop_start", np.arange(0, nf * 4, 4, dtype=np.int32))
    U, V = np.meshgrid(np.linspace(0, 1, nx, dtype=np.float32), np.linspace(1, 0, ny, dtype=np.float32))
    uv = np.stack([U.ravel(), V.ravel()], 1)[quads.ravel()]
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.ravel())
    me.update(calc_edges=True)
    me.validate()
    if hasattr(me, "shade_smooth"):
        me.shade_smooth()
    return me


def _node_group():
    ng = bpy.data.node_groups.get(GN_NAME)
    if ng is not None:
        return ng
    ng = bpy.data.node_groups.new(GN_NAME, 'GeometryNodeTree')
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    depth = ng.interface.new_socket(DEPTH_SOCKET, in_out='INPUT', socket_type='NodeSocketFloat')
    depth.default_value, depth.min_value = 0.04, 0.0
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    nodes, links = ng.nodes, ng.links
    gin, gout = nodes.new('NodeGroupInput'), nodes.new('NodeGroupOutput')
    attr = nodes.new('GeometryNodeInputNamedAttribute')
    attr.data_type = 'FLOAT'
    attr.inputs["Name"].default_value = ATTR
    mul = nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    xyz = nodes.new('ShaderNodeCombineXYZ')
    setpos = nodes.new('GeometryNodeSetPosition')
    for i, node in enumerate((gin, attr, mul, xyz, setpos, gout)):
        node.location = (i * 200, 0)
    links.new(gin.outputs["Geometry"], setpos.inputs["Geometry"])
    links.new(attr.outputs["Attribute"], mul.inputs[0])
    links.new(gin.outputs[DEPTH_SOCKET], mul.inputs[1])
    links.new(mul.outputs["Value"], xyz.inputs["Z"])
    links.new(xyz.outputs["Vector"], setpos.inputs["Offset"])
    links.new(setpos.outputs["Geometry"], gout.inputs["Geometry"])
    return ng


def _set_depth(obj, depth):
    mod = obj.modifiers.get(GN_NAME)
    if mod is None or mod.node_group is None:
        return
    ident = mod.node_group.interface.items_tree[DEPTH_SOCKET].identifier
    if hasattr(mod, "properties"):  # Blender 5.x: modifier inputs are RNA structs
        getattr(mod.properties.inputs, ident).value = depth
    else:  # 4.x: ID properties on the modifier
        mod[ident] = depth
    obj.update_tag()


def _material(obj, color_path):
    path = bpy.path.abspath(color_path) if color_path else ""
    if not os.path.isfile(path):
        return
    mat = bpy.data.materials.get(obj.name) or bpy.data.materials.new(obj.name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    tex = nodes.get("NT Color") or nodes.new('ShaderNodeTexImage')
    tex.name, tex.location = "NT Color", (-400, 300)
    tex.image = bpy.data.images.load(path, check_existing=True)
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if not obj.data.materials:
        obj.data.materials.append(mat)


def build(collection, props, obj=None):
    """Create (obj=None) or update a relief object. Returns (object, message)."""
    t0 = time.time()
    heights, natural, (W, H) = _height(props)
    ny, nx = heights.shape
    shape = (nx, ny, round(props.size, 6), round(W / H, 6))
    if obj is None or obj.get(MARK) is None or tuple(obj.get("nt_shape", ())) != shape:
        me = _build_mesh("NT Relief", nx, ny, props.size * W / H, props.size)
        if obj is None or obj.get(MARK) is None:
            obj = bpy.data.objects.new("NT Relief", me)
            collection.objects.link(obj)
        else:
            old = obj.data
            obj.data = me
            if old.users == 0:
                bpy.data.meshes.remove(old)
    me = obj.data
    attr = me.attributes.get(ATTR) or me.attributes.new(ATTR, 'FLOAT', 'POINT')
    attr.data.foreach_set("value", heights.ravel())
    me.update()
    mod = obj.modifiers.get(GN_NAME) or obj.modifiers.new(GN_NAME, 'NODES')
    mod.node_group = _node_group()
    _set_depth(obj, props.depth)
    obj[MARK], obj["nt_shape"], obj["nt_natural_depth"] = 1, shape, natural
    _material(obj, props.color_path)
    props.target = obj.name
    return obj, f"Рельеф {nx}×{ny} обновлён за {time.time() - t0:.1f} с"


def _target(context, props):
    obj = context.active_object if context else None
    if obj is not None and obj.get(MARK) is not None:
        return obj
    obj = bpy.data.objects.get(props.target)
    return obj if obj is not None and obj.get(MARK) is not None else None


def _rebuild(scene, reason):
    props = scene.nt_relief
    obj = bpy.data.objects.get(props.target)
    if obj is None or obj.get(MARK) is None:
        return
    try:
        _, msg = build(scene.collection, props, obj)
        print(f"[Рельеф] {reason}: {msg}")
    except Exception as e:  # keep the UI alive; the next change retries
        print(f"[Рельеф] {reason}: не удалось — {e}")
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            area.tag_redraw()


# ------------------------------------------------------------------ Live Mesh Update (sliders)

_live = {"scene": None, "due": 0.0}


def _live_tick():
    if time.time() < _live["due"]:
        return 0.05
    scene = bpy.data.scenes.get(_live["scene"] or "")
    if scene is not None:
        _rebuild(scene, "Live Mesh Update")
    return None


def _changed(self, context):
    """Every height slider: with Live Mesh Update on, rebuild shortly after the last move (drag-friendly)."""
    if not self.live_mesh:
        return
    _live.update(scene=context.scene.name, due=time.time() + 0.15)
    if not bpy.app.timers.is_registered(_live_tick):
        bpy.app.timers.register(_live_tick, first_interval=0.05)


def _depth_update(self, context):
    obj = _target(context, self)
    if obj is not None:
        _set_depth(obj, self.depth)


# ------------------------------------------------------------------ Autoupdate Map (file on disk)

_watch = {"scene": None, "stamp": None, "pending": None}


def _watch_tick():
    scene = bpy.data.scenes.get(_watch["scene"] or "")
    if scene is None or not scene.nt_relief.autoupdate_map:
        return None
    stamp = _stamp(bpy.path.abspath(scene.nt_relief.map_path))
    if stamp is None or stamp == _watch["stamp"]:
        _watch["pending"] = None
    elif stamp == _watch["pending"]:  # unchanged for a tick: the program finished writing
        _watch["stamp"], _watch["pending"] = stamp, None
        _rebuild(scene, "Autoupdate Map")
    else:
        _watch["pending"] = stamp
    return 0.5


def _autoupdate_toggle(self, context):
    if self.autoupdate_map:
        _watch.update(scene=context.scene.name, stamp=_stamp(bpy.path.abspath(self.map_path)), pending=None)
        if not bpy.app.timers.is_registered(_watch_tick):
            bpy.app.timers.register(_watch_tick, first_interval=0.5, persistent=True)
    elif bpy.app.timers.is_registered(_watch_tick):
        bpy.app.timers.unregister(_watch_tick)


# ------------------------------------------------------------------ UI

class NTRelief_Props(bpy.types.PropertyGroup):
    map_path: StringProperty(name="Карта", subtype='FILE_PATH', default=COMFY_NORMAL, update=_changed,
                             description="Нормал (или карта высот) — PNG/TIFF, лучше 16 бит")
    source: EnumProperty(name="Что в файле", update=_changed,
                         items=(('NORMAL', "Нормал", "Рельеф считается из нормала"),
                                ('HEIGHT', "Карта высот", "Файл — уже готовая карта высот: белое выше")))
    directx: BoolProperty(name="DirectX", update=_changed,
                          description="Нормал в формате DirectX (Unreal): зелёный канал перевёрнут")
    color_path: StringProperty(name="Текстура", subtype='FILE_PATH',
                               description="Необязательно: картинка на рельеф, чтобы видеть рисунок")
    density: IntProperty(name="Плотность сетки", default=1000, min=64, max=8000, update=_changed,
                         description="Сколько вершин по длинной стороне. Больше — детальнее, но тяжелее")
    size: FloatProperty(name="Высота плоскости", default=1.0, min=0.001, unit='LENGTH', update=_changed,
                        description="Размер плоскости по короткой стороне картинки")
    depth: FloatProperty(name="Глубина", default=0.04, min=0.0, soft_max=0.5, unit='LENGTH', update=_depth_update,
                         description="Насколько выдавлены самые высокие места. Меняется сразу")
    forms: FloatProperty(name="Крупные формы", default=35, min=0, max=100, subtype='PERCENTAGE', update=_changed,
                         description="Сколько общего объёма оставить: 0% — ровная панель только с деталями, "
                                     "100% — все большие выпуклости как есть (может появиться прогиб)")
    details: FloatProperty(name="Мелкие детали", default=40, min=0, max=100, subtype='PERCENTAGE', update=_changed,
                           description="Подчеркнуть мелочь: швы, грани, узоры. 0% — как в нормале")
    soften: FloatProperty(name="Сгладить обрывы", default=12, min=0, max=100, subtype='PERCENTAGE', update=_changed,
                          description="Резкие стенки на краях форм: 0% — оставить крутыми, "
                                      "больше — сделать пологими (меньше торчащих рёбер и выбросов)")
    edges: FloatProperty(name="Гасить края картинки", default=5, min=0, max=30, subtype='PERCENTAGE',
                         update=_changed,
                         description="Нейросети часто искажают нормал у самого края картинки — отсюда ямы и завалы "
                                     "по краям рельефа. Какую полосу у края не учитывать")
    cut_pits: FloatProperty(name="Срезать ямы", default=1, min=0, max=20, subtype='PERCENTAGE', update=_changed,
                            description="Самые глубокие точки (выбросы) срезаются, чтобы не съедали глубину")
    cut_peaks: FloatProperty(name="Срезать пики", default=0.1, min=0, max=20, subtype='PERCENTAGE',
                             update=_changed,
                             description="Самые высокие точки (выбросы) срезаются, чтобы не съедали глубину")
    live_mesh: BoolProperty(name="Live Mesh Update", update=_changed,
                            description="Двигаешь ползунок — рельеф сразу пересчитывается")
    autoupdate_map: BoolProperty(name="Autoupdate Map", update=_autoupdate_toggle,
                                 description="Файл карты изменился на диске (сохранил в Photoshop, "
                                             "перегенерил в ComfyUI) — рельеф обновится сам")
    show_more: BoolProperty(name="Дополнительно")
    target: StringProperty()


class NORMALTOOL_OT_relief_build(bpy.types.Operator):
    bl_idname = "normaltool.relief_build"
    bl_label = "Создать рельеф"
    bl_description = "Выделен рельеф — пересчитать его, иначе создать новый"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        props = context.scene.nt_relief
        try:
            obj, msg = build(context.collection, props, _target(context, props))
        except Exception as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}
        if context.mode == 'OBJECT':
            for o in context.selected_objects:
                o.select_set(False)
            obj.select_set(True)
            context.view_layer.objects.active = obj
        self.report({'INFO'}, msg)
        return {'FINISHED'}


class NORMALTOOL_OT_relief_natural_depth(bpy.types.Operator):
    bl_idname = "normaltool.relief_natural_depth"
    bl_label = "Как в нормале"
    bl_description = "Поставить глубину, при которой наклоны рельефа совпадают с нормалом"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        props = context.scene.nt_relief
        obj = _target(context, props)
        if obj is None or not obj.get("nt_natural_depth"):
            return {'CANCELLED'}
        props.depth = obj["nt_natural_depth"]
        return {'FINISHED'}


class NORMALTOOL_OT_relief_apply(bpy.types.Operator):
    bl_idname = "normaltool.relief_apply"
    bl_label = "Применить (для скульпта)"
    bl_description = "Запечь выдавливание в геометрию: дальше Sculpt Mode. Объект перестаёт быть живым рельефом"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.get(MARK) is not None and context.mode == 'OBJECT'

    def execute(self, context):
        obj = context.active_object
        bpy.ops.object.modifier_apply(modifier=GN_NAME)
        for key in (MARK, "nt_shape"):
            obj.pop(key, None)
        self.report({'INFO'}, f"{obj.name}: геометрия готова к скульпту")
        return {'FINISHED'}


class NORMALTOOL_PT_relief(bpy.types.Panel):
    bl_label = "Relief from Normal"
    bl_idname = "NORMALTOOL_PT_relief"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'NormalTool'

    def draw(self, context):
        props = context.scene.nt_relief
        col = self.layout.column()
        col.prop(props, "map_path", text="")
        row = col.row(align=True)
        row.prop(props, "source", expand=True)
        if props.source == 'NORMAL':
            row.prop(props, "directx", toggle=True)
        col.prop(props, "color_path")

        box = col.box()
        box.label(text="Сетка", icon='MESH_GRID')
        box.prop(props, "density")
        size = _image_size(bpy.path.abspath(props.map_path))
        sub = box.column(align=True)
        sub.scale_y = 0.8
        if size is None:
            sub.label(text="Размер картинки не прочитать", icon='QUESTION')
        else:
            W, H = size
            nx, ny = _grid_size(props.density, W, H)
            sub.label(text=f"Картинка {W}×{H}", icon='IMAGE_DATA')
            sub.label(text=f"Сетка {nx}×{ny} = {_count(nx * ny)} вершин", icon='MESH_GRID')
        box.prop(props, "size")

        box = col.box()
        box.label(text="Рельеф", icon='MOD_DISPLACE')
        obj = _target(context, props)
        row = box.row(align=True)
        row.prop(props, "depth")
        if obj is not None and obj.get("nt_natural_depth"):
            row.operator(NORMALTOOL_OT_relief_natural_depth.bl_idname,
                         text=f"{obj['nt_natural_depth']:.3f}", icon='LOOP_BACK')
        if props.source == 'NORMAL':
            box.prop(props, "forms", slider=True)
            box.prop(props, "details", slider=True)
            box.prop(props, "soften", slider=True)
            more = box.column()
            more.prop(props, "show_more", icon='TRIA_DOWN' if props.show_more else 'TRIA_RIGHT', emboss=False)
            if props.show_more:
                more.prop(props, "edges", slider=True)
                more.prop(props, "cut_pits", slider=True)
                more.prop(props, "cut_peaks", slider=True)

        col.separator()
        col.operator(NORMALTOOL_OT_relief_build.bl_idname,
                     text="Пересчитать рельеф" if obj is not None else "Создать рельеф", icon='MOD_DISPLACE')
        row = col.row(align=True)
        row.prop(props, "live_mesh", toggle=True, icon='MOD_DYNAMICPAINT')
        row.prop(props, "autoupdate_map", toggle=True, icon='FILE_REFRESH')
        col.operator(NORMALTOOL_OT_relief_apply.bl_idname, icon='SCULPTMODE_HLT')


classes = (NTRelief_Props, NORMALTOOL_OT_relief_build, NORMALTOOL_OT_relief_natural_depth,
           NORMALTOOL_OT_relief_apply, NORMALTOOL_PT_relief)


def register():
    _reload_submodules()
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.nt_relief = PointerProperty(type=NTRelief_Props)


def unregister():
    for fn in (_watch_tick, _live_tick):
        if bpy.app.timers.is_registered(fn):
            bpy.app.timers.unregister(fn)
    _cache.clear()
    del bpy.types.Scene.nt_relief
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
