// Baku 0.7.5 Psychoscript. Run in a fresh session (see bao_spot.blood.in).
// The end card plays frames 1–180, then the opening continues at frame 181.
const scene = C.scene;
scene.frame_end = 300;
scene.render.film_transparent = true;
scene.render.image_settings.color_mode = "RGBA";
scene.view_settings.view_transform = "Khronos PBR Neutral";
scene.eevee.taa_render_samples = 16;
scene.world = D.worlds.new("Studio");
scene.world.color = [0.13, 0.12, 0.14];

function object(name, data, parent, position = [0, 0, 0]) {
    const ob = D.objects.new(name, data);
    scene.collection.objects.link(ob);
    if (parent) ob.parent = parent;
    ob.location = position;
    return ob;
}

function surface(name, rgb, metal, rough, glow = 0) {
    const m = D.materials.new(name);
    m.use_nodes = true;
    const pins = m.node_tree.nodes.get("Principled BSDF").inputs;
    pins.get("Base Color").default_value = [...rgb, 1];
    pins.get("Metallic").default_value = metal;
    pins.get("Roughness").default_value = rough;
    if (glow) {
        pins.get("Emission Color").default_value = [...rgb, 1];
        pins.get("Emission Strength").default_value = glow;
    }
    return m;
}

const ruby = surface("Ruby enamel", [0.67, 0.004, 0.029], 0.46, 0.23, 0.47);
const red = surface("Illuminated track", [1, 0.003, 0.024], 0.25, 0.21, 2);
const steel = surface("Steel", [0.47, 0.47, 0.49], 0.87, 0.24);
const gunmetal = surface("Gunmetal", [0.083, 0.075, 0.088], 0.78, 0.28);
const black = surface("Obsidian", [0.009, 0.007, 0.012], 0.31, 0.34);
const pearl = surface("Porcelain", [0.66, 0.64, 0.6], 0.24, 0.24, 0.35);
const mount = object("Pivot", null);
const rotor = object("Path", null, mount);
const rim = object("Bezel", null, mount);
const tau = 2 * Math.PI;

// Revolve a closed radial profile. Duplicate the corners to keep the facets sharp.
function lathe(name, parent, mat, profile, steps = 192, smooth = true) {
    const points = [], faces = [];
    for (let j = 0; j < profile.length; j++) {
        const base = points.length;
        for (let i = 0; i < steps; i++) {
            const a = i * tau / steps;
            for (const [r, z] of [profile[j], profile[(j + 1) % profile.length]]) {
                points.push([r * Math.cos(a), r * Math.sin(a), z]);
            }
            const here = base + 2 * i, next = base + 2 * ((i + 1) % steps);
            faces.push([here, next, next + 1, here + 1]);
        }
    }
    const mesh = D.meshes.new(name);
    mesh.from_pydata(points, [], faces);
    mesh.materials.append(mat);
    if (smooth) mesh.shade_smooth();
    return object(name, mesh, parent);
}

function band(name, parent, mat, radius, width, z, depth) {
    const a = radius - width / 2, b = radius + width / 2;
    const bevel = Math.min(width * 0.26, depth * 0.38, 0.026);
    return lathe(name, parent, mat, [
        [a, z-depth], [b, z-depth], [b, z-bevel], [b-bevel, z],
        [a+bevel, z], [a, z-bevel]
    ]);
}

band("Case", rim, gunmetal, 2.07, 0.31, -0.03, 0.18);
band("Outer lip", rim, steel, 2.21, 0.044, 0.005, 0.05);
band("Outer tracer", rim, red, 2.145, 0.014, -0.02, 0.02);
band("Inner lip", rim, steel, 1.944, 0.042, 0.004, 0.05);
band("Orbit", rotor, steel, 1.705, 0.04, 0.014, 0.054);
band("Signal", rotor, red, 1.705, 0.013, 0.023, 0.012);
band("Seat", mount, gunmetal, 1.353, 0.116, 0.06, 0.185);
band("Polished edge", mount, steel, 1.401, 0.018, 0.073, 0.025);
band("Backplate", mount, black, 0.65, 1.30, -0.056, 0.064);
band("Hairline", mount, ruby, 1.262, 0.013, -0.046, 0.014);

for (let i = 0; i < 96; i++) {
    const a = i * tau / 96;
    const major = i % 8 === 0;
    bpy.ops.mesh.primitive_cube_add({size: 1});
    const tick = C.object;
    tick.parent = rim;
    tick.name = "Index";
    tick.location = [2.055 * Math.cos(a), 2.055 * Math.sin(a), -0.022];
    tick.rotation_euler[2] = a;
    tick.scale = [major ? 0.129 : 0.063, major ? 0.036 : 0.013, 0.019];
    tick.data.materials.append(major ? pearl : steel);
}

for (let i = 0; i < 8; i++) {
    const angle = i * tau / 8;
    const socket = object("Socket", null, rotor, [1.705 * Math.cos(angle), 1.705 * Math.sin(angle), 0.058]);
    band("Collet", socket, gunmetal, 0.102, 0.204, 0.025, 0.108);
    band("Setting", socket, steel, 0.181, 0.04, 0.055, 0.045);
    if (i === 3) band("Next", socket, red, 0.236, 0.032, 0.02, 0.048);
    lathe("Jewel", socket, i < 3 || i > 5 ? ruby : pearl,
        [[0, 0.026], [0.143, 0.026], [0.143, 0.07], [0.089, 0.126], [0, 0.138]], 12, false);
}

// Trace the outer arc and the two sides of the negative space in assets/icon.svg.
// Trim each cubic at the circle so the winding makes one extrudable silhouette.
const outline = [];
const cy = 31 + Math.sqrt(18.5 ** 2 - 16 ** 2);
function cubic(p, q, r, s, t) {
    const u = 1 - t;
    return p.map((v, k) => u**3*v + 3*u*u*t*q[k] + 3*u*t*t*r[k] + t**3*s[k]);
}
function trace(p, q, r, s, trim = false) {
    for (let i = 0; i <= 48; i++) {
        const point = cubic(p, q, r, s, i / 48);
        if (!trim || Math.hypot(point[0]-32, point[1]-cy) < 18.5) outline.push(point);
    }
}
function arc(start, end) {
    for (let i = 1; i < 64; i++) {
        const a = start + (end-start) * i/64;
        outline.push([32 + 18.5*Math.cos(a), cy + 18.5*Math.sin(a)]);
    }
}
const shoulder = Math.atan2(31-cy, 16);
const angleOf = ([x,y]) => Math.atan2(y-cy, x-32);
trace([32,22], [44,32], [22,33], [35,39]);
trace([35,39], [47,44], [43,52], [36,61], true);
arc(angleOf(outline.at(-1)), shoulder);
outline.push([48,31]);
trace([34,7], [32.667,4.733], [31.333,4.733], [30,7]);
outline.push([16,31]);
const left = outline.length;
trace([22,61], [43,42], [20,47], [25,36], true);
const cut = outline.splice(left);
arc(Math.PI-shoulder, angleOf(cut[0]));
outline.push(...cut);
trace([25,36], [27,31], [38,31], [32,22]);
const logo = D.curves.new("Bao", "CURVE");
logo.dimensions = "2D";
logo.fill_mode = "BOTH";
logo.extrude = 0.074;
logo.bevel_depth = 0.024;
logo.bevel_resolution = 4;
const contour = logo.splines.new("POLY");
const unique = outline.filter(([x,y], i) => i && (x !== outline[i-1][0] || y !== outline[i-1][1]));
contour.points.add(unique.length - 1);
unique.forEach(([x,y], i) => { contour.points[i].co = [(x-32)*0.041, (32-y)*0.041, 0, 1]; });
contour.use_cyclic_u = true;
logo.materials.append(ruby);
object("Bao", logo, mount, [0, 0, 0.068]);

function softbox(name, position, color, power, width, height) {
    const data = D.lights.new(name, "AREA");
    data.color = color;
    data.energy = power;
    data.shape = "RECTANGLE";
    data.size = width;
    data.size_y = height;
    const light = object(name, data, null, position);
    light.rotation_euler = Vector([0,0,0]).sub(light.location).to_track_quat("-Z", "Y").to_euler();
}
softbox("Key", [-3.5,4,4], [1,0.94,0.9], 490, 5, 1.6);
softbox("Strip", [4,1,2.5], [0.82,0.88,1], 370, 1.2, 5);
softbox("Bounce", [0,-4,1.2], [1,0.014,0.038], 460, 5, 1);
softbox("Rim", [-3,0,-2], [1,0.025,0.042], 610, 2, 4);
const camera = object("Lens", D.cameras.new("Lens"), null, [0,0,10]);
camera.data.lens = 71;
scene.camera = camera;

for (const [frame, pitch, yaw, twist, orbit, distance] of [
    [1, -26, 49, -19, -74, 11.2], [56, 9, -14, 3, -24, 10.15],
    [135, 3, -6, 0, -9, 10.05], [181, -5, 8, 0, 0, 10],
    [253, 7, 17, 2, 22, 9.88], [300, 12, -21, -3, 56, 9.8]
]) {
    const rad = Math.PI / 180;
    mount.rotation_euler = [pitch*rad, yaw*rad, twist*rad];
    rotor.rotation_euler[2] = orbit*rad;
    rim.rotation_euler[2] = -orbit*rad*0.64;
    for (const piece of [mount, rotor, rim]) piece.keyframe_insert("rotation_euler", {frame});
    camera.location[2] = distance;
    camera.keyframe_insert("location", {frame});
}
scene.frame_set(1);
