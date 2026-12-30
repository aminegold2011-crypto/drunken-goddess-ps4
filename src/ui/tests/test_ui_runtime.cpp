// Host tests for the r06 data-driven UI screen/layout runtime (synthetic
// dgps4.ui_screen/1 screens): JSON reader, layout engine, state bindings,
// focus navigation, pointer hit testing/clicks and ScreenRenderer output.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>

#include "test_framework.h"
#include "test_helpers.h"
#include "ui/runtime/ui_json.h"
#include "ui/runtime/ui_screen_renderer.h"
#include "ui/runtime/ui_screen_runtime.h"
#include "ui/software_quad_sink.h"

using namespace dg::ui;

namespace {

bool load_syn(ScreenRuntime& rt, const std::string& json, std::string* err = nullptr)
{
    // There is no 5x7 fallback: load the deterministic synthetic fixture faces
    // so text measurement/wrapping and glyph rendering are exercised.
    if (rt.fonts().empty()) {
        rt.fonts() = testhelpers::make_fixture_stack();
    }
    std::string local;
    const bool ok = rt.load_synthetic(json, &local);
    if (err) {
        *err = local;
    }
    return ok;
}

UIRect rect_of(const ScreenRuntime& rt, const char* path)
{
    const int idx = rt.find_node(path);
    CHECK_MSG(idx >= 0, std::string("missing node path: ") + path);
    return rt.node_rect(idx);
}

void check_rect(const UIRect& r, float x, float y, float w, float h, float eps = 0.01f)
{
    CHECK_NEAR(r.x, x, eps);
    CHECK_NEAR(r.y, y, eps);
    CHECK_NEAR(r.w, w, eps);
    CHECK_NEAR(r.h, h, eps);
}

struct Rgba {
    uint8_t r = 0, g = 0, b = 0, a = 0;
};

Rgba pixel_at(const SoftwareQuadSink& sink, int x, int y)
{
    CHECK(x >= 0 && y >= 0 && x < static_cast<int>(sink.width()) &&
          y < static_cast<int>(sink.height()));
    const std::vector<uint8_t>& p = sink.pixels();
    const std::size_t i =
        (static_cast<std::size_t>(y) * sink.width() + static_cast<std::size_t>(x)) * 4u;
    return Rgba{p[i], p[i + 1], p[i + 2], p[i + 3]};
}

void check_rgb(const Rgba& c, int r, int g, int b, int eps = 2)
{
    CHECK_NEAR(static_cast<int>(c.r), r, eps);
    CHECK_NEAR(static_cast<int>(c.g), g, eps);
    CHECK_NEAR(static_cast<int>(c.b), b, eps);
    CHECK_EQ(static_cast<int>(c.a), 255);
}

const char* kCanvasScreen = R"json(
{
  "schema": "dgps4.ui_screen/1",
  "name": "canvas_anchors",
  "root": {
    "type": "CanvasPanel",
    "name": "Root",
    "visibility": "SelfHitTestInvisible",
    "children": [
      {"type": "Image", "name": "Stretch", "tint": "#808080FF",
       "slot": {"class": "CanvasPanelSlot", "anchors": {"min": [0, 0], "max": [1, 1]},
                "offsets": [10, 20, 30, 40], "alignment": [0, 0]}},
      {"type": "Image", "name": "Center", "tint": "#808080FF",
       "slot": {"class": "CanvasPanelSlot", "anchors": [0.5, 0.5, 0.5, 0.5],
                "offsets": [-100, -40, 200, 80], "alignment": [0.5, 0.5]}},
      {"type": "Image", "name": "TopLeft", "tint": "#808080FF",
       "slot": {"class": "CanvasPanelSlot", "anchors": [0, 0, 0, 0],
                "offsets": [50, 60, 120, 30], "alignment": [0, 0]}},
      {"type": "TextBlock", "name": "AutoText", "text": "AB", "font_size": 24,
       "slot": {"class": "CanvasPanelSlot", "anchors": [0, 0, 0, 0],
                "offsets": [100, 200, 0, 0], "alignment": [1, 1], "auto_size": true}},
      {"type": "Image", "name": "Low", "tint": "#404040FF", "on_click": "low",
       "slot": {"class": "CanvasPanelSlot", "anchors": [0, 0, 0, 0],
                "offsets": [300, 300, 200, 200], "alignment": [0, 0], "z_order": 0}},
      {"type": "Image", "name": "High", "tint": "#606060FF", "on_click": "high",
       "slot": {"class": "CanvasPanelSlot", "anchors": [0, 0, 0, 0],
                "offsets": [380, 380, 100, 100], "alignment": [0, 0], "z_order": 5}}
    ]
  }
}
)json";

}  // namespace

TEST_CASE("r06_json_parser")
{
    JsonValue v;
    std::string err;
    CHECK(parse_json(
        "\xEF\xBB\xBF{\"a\":1,\"b\":[true,false,null,\"x\\u00a9\"],\"c\":\"\\ud83d\\ude00\","
        "\"neg\":-2.5e2}",
        &v, &err));
    CHECK(v.is_object());
    CHECK_EQ(v.get_int("a"), 1);
    CHECK_EQ(v.get_number("neg"), -250.0);
    const JsonValue* b = v.find("b");
    CHECK(b && b->is_array() && b->array_items.size() == 4);
    CHECK(b->array_items[0].bool_value);
    CHECK(!b->array_items[1].bool_value);
    CHECK(b->array_items[2].is_null());
    CHECK_EQ(b->array_items[3].string_value, std::string("x\xC2\xA9"));
    CHECK_EQ(v.get_string("c"), std::string("\xF0\x9F\x98\x80"));
    CHECK(v.find_any({"missing", "a"}) != nullptr);
    CHECK_EQ(v.get_string("missing", "def"), std::string("def"));
    CHECK_EQ(v.get_bool("missing", true), true);

    const char* bad_inputs[] = {
        "",
        "{",
        "{\"a\":1} trailing",
        "[1,2",
        "\"abc",
        "01",
        "1e999",
        "{\"a\":}",
        "{\"a\":1,}",
        "[1,]",
        "\"\\x\"",
        "\"\\ud83d\"",
        "\"\\udc00\"",
    };
    for (const char* bad : bad_inputs) {
        JsonValue out;
        std::string error;
        CHECK_MSG(!parse_json(bad, &out, &error), std::string("should fail: ") + bad);
        CHECK_MSG(error.find("offset") != std::string::npos, error);
    }
    JsonValue file_out;
    std::string ferr;
    CHECK(!load_json_file("definitely_missing_r06_file.json", &file_out, &ferr));
    CHECK(ferr.find("cannot open file") != std::string::npos);
}

TEST_CASE("r06_synthetic_schema_errors")
{
    ScreenRuntime rt;
    std::string err;

    const char* bad_screens[] = {
        R"json({"schema":"other/1","root":{"type":"Image"}})json",
        R"json({"schema":"dgps4.ui_screen/1"})json",
        R"json({"schema":"dgps4.ui_screen/1","root":{"type":"Bogus"}})json",
        R"json({"schema":"dgps4.ui_screen/1","design_size":[0,100],"root":{"type":"Image"}})json",
        R"json({"schema":"dgps4.ui_screen/1","root":{"type":"CanvasPanel","children":{}}})json",
        R"json({"schema":"dgps4.ui_screen/1","root":{"type":"Image","visible_when":""}})json",
        R"json({"schema":"dgps4.ui_screen/1","root":{"type":"Image","visible_when":{"var":"x","eq":{}}}})json",
        R"json({"schema":"dgps4.ui_screen/1","root":{"type":"TextBlock","justify":"diagonal"}})json",
        R"json({"schema":"dgps4.ui_screen/1","root":{"type":"Image","opacity":"high"}})json",
        R"json({"schema":"dgps4.ui_screen/1","root":{"type":"Image","children":"x"}})json",
    };
    for (const char* json : bad_screens) {
        ScreenRuntime fresh;
        std::string error;
        CHECK_MSG(!fresh.load_synthetic(json, &error), std::string("should fail: ") + json);
        CHECK(!error.empty());
        CHECK(!fresh.ready());
    }

    // A failed load leaves the previously loaded screen untouched.
    CHECK_MSG(load_syn(rt, kCanvasScreen, &err), err);
    const int before = rt.node_count();
    std::string load_error;
    CHECK(!rt.load_synthetic("{\"schema\":\"wrong\"}", &load_error));
    CHECK(rt.ready());
    CHECK_EQ(rt.node_count(), before);
    CHECK(rt.find_node("Root/Center") >= 0);
}

TEST_CASE("r06_canvas_anchors_zorder_and_view_transform")
{
    ScreenRuntime rt;
    std::string err;
    CHECK_MSG(load_syn(rt, kCanvasScreen, &err), err);

    CHECK_EQ(rt.node_count(), 7);
    check_rect(rect_of(rt, "Root"), 0, 0, 1920, 1080);
    // Stretch both axes.
    check_rect(rect_of(rt, "Root/Stretch"), 10, 20, 1880, 1020);
    // Fixed anchors + alignment + offsets.right/bottom as size.
    check_rect(rect_of(rt, "Root/Center"), 760, 460, 200, 80);
    check_rect(rect_of(rt, "Root/TopLeft"), 50, 60, 120, 30);
    // Auto-size with bottom/right alignment.
    const int auto_idx = rt.find_node("Root/AutoText");
    const UIRect auto_rect = rect_of(rt, "Root/AutoText");
    const Vec2f auto_desired = rt.layout().desired[static_cast<std::size_t>(auto_idx)];
    CHECK(auto_desired.x > 0.0f);
    CHECK(auto_desired.y > 0.0f);
    CHECK_NEAR(auto_rect.w, auto_desired.x, 0.01);
    CHECK_NEAR(auto_rect.h, auto_desired.y, 0.01);
    CHECK_NEAR(auto_rect.right(), 100.0, 0.01);
    CHECK_NEAR(auto_rect.bottom(), 200.0, 0.01);

    // z_order: Low painted before High even though High is later in JSON too.
    const std::vector<int>& order = rt.paint_order();
    const int low = rt.find_node("Root/Low");
    const int high = rt.find_node("Root/High");
    CHECK(low >= 0 && high >= 0);
    int low_pos = -1, high_pos = -1;
    for (std::size_t i = 0; i < order.size(); ++i) {
        if (order[i] == low) low_pos = static_cast<int>(i);
        if (order[i] == high) high_pos = static_cast<int>(i);
    }
    CHECK(low_pos >= 0 && high_pos > low_pos);

    // Default view is 1920x1080 -> identity transform.
    CHECK_NEAR(rt.view().scale, 1.0, 1e-5);
    CHECK_EQ(rt.hit_test(400.0f, 400.0f), high);
    CHECK_EQ(rt.hit_test(320.0f, 320.0f), low);
    CHECK_EQ(rt.hit_test(10.0f, 10.0f), -1);  // root is SelfHitTestInvisible

    // Clamp/bounds tests for hit testing.
    rt.pointer_move(400.0f, 400.0f);
    CHECK_EQ(rt.hovered(), high);
    CHECK(rt.pointer_down(320.0f, 320.0f));
    CHECK_EQ(rt.pressed(), low);
    CHECK_EQ(rt.hovered(), low);
    CHECK(rt.pointer_up(320.0f, 320.0f));
    CHECK_EQ(rt.clicks().size(), static_cast<std::size_t>(1));
    CHECK_EQ(rt.clicks()[0].action, std::string("low"));
    rt.clear_events();

    CHECK(rt.pointer_down(400.0f, 400.0f));
    CHECK(rt.pointer_up(400.0f, 400.0f));
    CHECK_EQ(rt.actions().size(), static_cast<std::size_t>(1));
    CHECK_EQ(rt.actions()[0], std::string("high"));

    // Fit mode letterboxing at 1000x1000.
    rt.set_viewport(1000.0f, 1000.0f);
    const float s = 1000.0f / 1920.0f;
    CHECK_NEAR(rt.view().scale, s, 1e-5);
    CHECK_NEAR(rt.view().offset_x, 0.0, 0.01);
    CHECK_NEAR(rt.view().offset_y, (1000.0f - 1080.0f * s) * 0.5f, 0.01);
    const UIRect full_screen = rt.view().to_screen(UIRect{0, 0, 1920, 1080});
    CHECK_NEAR(full_screen.y, 218.75, 0.01);
    CHECK_NEAR(full_screen.h, 562.5, 0.01);
    float dx = 0, dy = 0;
    CHECK(rt.view().to_design(400.0f * s, 218.75f + 400.0f * s, &dx, &dy));
    CHECK_NEAR(dx, 400.0, 0.01);
    CHECK_NEAR(dy, 400.0, 0.01);
    // Pointer coordinates in letterboxed viewport still hit High.
    CHECK_EQ(rt.hit_test(400.0f * s, 218.75f + 400.0f * s), high);
    CHECK_EQ(rt.hit_test(400.0f * s, 100.0f), -1);  // above the letterboxed screen

    // Stretch mode scales axes independently.
    rt.set_scale_mode(ScaleMode::Stretch);
    rt.set_viewport(800.0f, 600.0f);
    CHECK_NEAR(rt.view().scale_x, 800.0 / 1920.0, 1e-5);
    CHECK_NEAR(rt.view().scale_y, 600.0 / 1080.0, 1e-5);
    CHECK_NEAR(rt.view().offset_x, 0.0, 0.01);
    CHECK_NEAR(rt.view().offset_y, 0.0, 0.01);
    const UIRect stretched = rt.view().to_screen(UIRect{100, 200, 300, 100});
    CHECK_NEAR(stretched.x, 100.0 * 800.0 / 1920.0, 0.01);
    CHECK_NEAR(stretched.y, 200.0 * 600.0 / 1080.0, 0.01);
    CHECK_NEAR(stretched.w, 300.0 * 800.0 / 1920.0, 0.01);
    CHECK_NEAR(stretched.h, 100.0 * 600.0 / 1080.0, 0.01);

    // Invalid viewport values are ignored.
    rt.set_viewport(0.0f, 100.0f);
    CHECK_NEAR(rt.viewport_width(), 800.0, 0.01);

    // Fit at 800x600: uniform scale with vertical letterbox.
    rt.set_scale_mode(ScaleMode::Fit);
    rt.set_viewport(800.0f, 600.0f);
    CHECK_NEAR(rt.view().scale, 800.0 / 1920.0, 1e-5);
    CHECK_NEAR(rt.view().offset_y, 75.0, 0.01);
}

TEST_CASE("r06_box_layouts")
{
    ScreenRuntime rt;
    std::string err;

    // VerticalBox: fixed, automatic, Fill weights + padding.
    const char* vbox = R"json(
    {"schema":"dgps4.ui_screen/1","name":"vbox","root":{"type":"CanvasPanel","name":"Root","children":[
      {"type":"VerticalBox","name":"VBox","slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],
       "offsets":[0,0,400,300],"alignment":[0,0]},"children":[
        {"type":"SizeBox","name":"A","height_override":50,
         "slot":{"class":"VerticalBoxSlot","padding":{"top":10,"bottom":5},
                 "horizontal_alignment":"Fill","vertical_alignment":"Center","size":{"rule":"Automatic"}}},
        {"type":"Spacer","name":"B","size":[0,40],"slot":{"class":"VerticalBoxSlot"}},
        {"type":"SizeBox","name":"C","height_override":30,
         "slot":{"class":"VerticalBoxSlot","size":{"rule":"Fill","value":1}}},
        {"type":"SizeBox","name":"D","height_override":10,
         "slot":{"class":"VerticalBoxSlot","size":{"rule":"Fill","value":3}}}
      ]}]}})json";
    CHECK_MSG(load_syn(rt, vbox, &err), err);
    check_rect(rect_of(rt, "Root/VBox"), 0, 0, 400, 300);
    check_rect(rect_of(rt, "Root/VBox/A"), 0, 10, 400, 50);
    check_rect(rect_of(rt, "Root/VBox/B"), 0, 65, 400, 40);
    check_rect(rect_of(rt, "Root/VBox/C"), 0, 105, 400, 48.75);
    check_rect(rect_of(rt, "Root/VBox/D"), 0, 153.75, 400, 146.25);

    // HorizontalBox: padding, Fill weights, per-axis alignment.
    const char* hbox = R"json(
    {"schema":"dgps4.ui_screen/1","name":"hbox","root":{"type":"CanvasPanel","name":"Root","children":[
      {"type":"HorizontalBox","name":"HBox","slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],
       "offsets":[0,0,400,300],"alignment":[0,0]},"children":[
        {"type":"SizeBox","name":"A","width_override":60,"height_override":20,
         "slot":{"class":"HorizontalBoxSlot","padding":{"left":5,"right":15}}},
        {"type":"SizeBox","name":"B","width_override":10,"height_override":20,
         "slot":{"class":"HorizontalBoxSlot","size":{"rule":"Fill","value":1},
                 "vertical_alignment":"Top","horizontal_alignment":"Fill"}},
        {"type":"SizeBox","name":"C","width_override":10,"height_override":30,
         "slot":{"class":"HorizontalBoxSlot","size":{"rule":"Fill","value":3},
                 "vertical_alignment":"Bottom","horizontal_alignment":"Fill"}}
      ]}]}})json";
    CHECK_MSG(load_syn(rt, hbox, &err), err);
    check_rect(rect_of(rt, "Root/HBox/A"), 5, 0, 60, 300);
    check_rect(rect_of(rt, "Root/HBox/B"), 80, 0, 80, 20);
    check_rect(rect_of(rt, "Root/HBox/C"), 160, 270, 240, 30);

    // Overlay: slot padding + alignment; Border content padding; SizeBox auto-size.
    const char* overlay = R"json(
    {"schema":"dgps4.ui_screen/1","name":"overlay","root":{"type":"CanvasPanel","name":"Root","children":[
      {"type":"Overlay","name":"Ov","slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],
       "offsets":[0,0,400,300],"alignment":[0,0]},"children":[
        {"type":"SizeBox","name":"Center","width_override":100,"height_override":50,
         "slot":{"class":"OverlaySlot","padding":[10,20,10,30],
                 "horizontal_alignment":"Center","vertical_alignment":"Center"}},
        {"type":"SizeBox","name":"Corner","width_override":30,"height_override":20,
         "slot":{"class":"OverlaySlot","horizontal_alignment":"Right","vertical_alignment":"Bottom"}}
      ]},
      {"type":"Border","name":"Bd","padding":[8,12,16,20],"background":{"tint":"#FF000080"},
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,400,300,200],"alignment":[0,0]},
       "children":[{"type":"SizeBox","name":"Inner","width_override":50,"height_override":40}]},
      {"type":"SizeBox","name":"AutoSize","width_override":300,"height_override":120,
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[10,700,0,0],
               "alignment":[0,0],"auto_size":true},
       "children":[{"type":"Spacer","name":"Fill","size":[10,10]}]}
    ]}})json";
    CHECK_MSG(load_syn(rt, overlay, &err), err);
    check_rect(rect_of(rt, "Root/Ov/Center"), 150, 120, 100, 50);
    check_rect(rect_of(rt, "Root/Ov/Corner"), 370, 280, 30, 20);
    check_rect(rect_of(rt, "Root/Bd"), 0, 400, 300, 200);
    check_rect(rect_of(rt, "Root/Bd/Inner"), 8, 412, 276, 168);
    check_rect(rect_of(rt, "Root/AutoSize"), 10, 700, 300, 120);
    check_rect(rect_of(rt, "Root/AutoSize/Fill"), 10, 700, 300, 120);

    // ScaleBox modes.
    const char* scalebox = R"json(
    {"schema":"dgps4.ui_screen/1","name":"scalebox","root":{"type":"CanvasPanel","name":"Root","children":[
      {"type":"ScaleBox","name":"Fit","slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],
       "offsets":[0,0,400,400],"alignment":[0,0]},"children":[{"type":"Spacer","name":"C","size":[200,100]}]},
      {"type":"ScaleBox","name":"Down","stretch":"ScaleToFit","stretch_direction":"DownOnly",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[500,0,400,400],"alignment":[0,0]},
       "children":[{"type":"Spacer","name":"C","size":[200,100]}]},
      {"type":"ScaleBox","name":"User","stretch":"UserSpecified","user_scale":0.5,
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,500,400,400],"alignment":[0,0]},
       "children":[{"type":"Spacer","name":"C","size":[200,100]}]},
      {"type":"ScaleBox","name":"Fill","stretch":"Fill",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[500,500,400,400],"alignment":[0,0]},
       "children":[{"type":"Spacer","name":"C","size":[200,100]}]}
    ]}})json";
    CHECK_MSG(load_syn(rt, scalebox, &err), err);
    check_rect(rect_of(rt, "Root/Fit/C"), 0, 100, 400, 200);
    check_rect(rect_of(rt, "Root/Down/C"), 600, 150, 200, 100);
    check_rect(rect_of(rt, "Root/User/C"), 150, 675, 100, 50);
    check_rect(rect_of(rt, "Root/Fill/C"), 500, 500, 400, 400);

    // WidgetSwitcher only arranges the active child.
    const char* switcher = R"json(
    {"schema":"dgps4.ui_screen/1","name":"switcher","root":{"type":"CanvasPanel","name":"Root","children":[
      {"type":"WidgetSwitcher","name":"Sw","active_index":0,
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,0,500,100],"alignment":[0,0]},
       "children":[
        {"type":"Spacer","name":"S0","size":[100,10]},
        {"type":"Spacer","name":"S1","size":[200,20]},
        {"type":"Spacer","name":"S2","size":[300,30]}
      ]}]}})json";
    CHECK_MSG(load_syn(rt, switcher, &err), err);
    CHECK(rt.is_arranged(rt.find_node("Root/Sw/S0")));
    CHECK(!rt.is_arranged(rt.find_node("Root/Sw/S1")));
    CHECK(!rt.is_drawn(rt.find_node("Root/Sw/S2")));
    check_rect(rect_of(rt, "Root/Sw/S0"), 0, 0, 500, 100);
    CHECK(rt.set_switcher_index("Root/Sw", 2));
    CHECK(!rt.is_arranged(rt.find_node("Root/Sw/S0")));
    CHECK(rt.is_arranged(rt.find_node("Root/Sw/S2")));
    check_rect(rect_of(rt, "Root/Sw/S2"), 0, 0, 500, 100);
    CHECK(!rt.set_switcher_index("Root/Sw", 3));
    CHECK(!rt.set_switcher_index("Root/Sw", -1));
    CHECK(!rt.set_switcher_index("Root", 0));
    CHECK(!rt.set_switcher_index("Root/Missing", 0));

    // GridPanel cells with GridSlot padding and alignment.
    const char* grid = R"json(
    {"schema":"dgps4.ui_screen/1","name":"grid","root":{"type":"CanvasPanel","name":"Root","children":[
      {"type":"GridPanel","name":"G","slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],
       "offsets":[0,0,400,300],"alignment":[0,0]},"children":[
        {"type":"SizeBox","name":"A","width_override":60,"height_override":20,
         "slot":{"class":"GridSlot","row":0,"column":0,"padding":[1,2,3,4]}},
        {"type":"SizeBox","name":"B","width_override":30,"height_override":10,
         "slot":{"class":"GridSlot","row":0,"column":1,"vertical_alignment":"Bottom",
                 "horizontal_alignment":"Fill"}},
        {"type":"SizeBox","name":"C","width_override":20,"height_override":15,
         "slot":{"class":"GridSlot","row":1,"column":0}}
      ]}]}})json";
    CHECK_MSG(load_syn(rt, grid, &err), err);
    check_rect(rect_of(rt, "Root/G/A"), 1, 2, 60, 20);
    check_rect(rect_of(rt, "Root/G/B"), 64, 16, 30, 10);
    check_rect(rect_of(rt, "Root/G/C"), 0, 26, 64, 15);

    // UniformGridPanel: cols = ceil(sqrt(n)), SlotPadding, implicit cell indices.
    const char* ugrid = R"json(
    {"schema":"dgps4.ui_screen/1","name":"ugrid","root":{"type":"CanvasPanel","name":"Root","children":[
      {"type":"UniformGridPanel","name":"U","slot_padding":[5,5,5,5],
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,0,300,200],"alignment":[0,0]},
       "children":[
        {"type":"SizeBox","name":"A","width_override":20,"height_override":10},
        {"type":"SizeBox","name":"B","width_override":20,"height_override":10},
        {"type":"SizeBox","name":"C","width_override":20,"height_override":10}
      ]}]}})json";
    CHECK_MSG(load_syn(rt, ugrid, &err), err);
    check_rect(rect_of(rt, "Root/U/A"), 5, 5, 140, 90);
    check_rect(rect_of(rt, "Root/U/B"), 155, 5, 140, 90);
    check_rect(rect_of(rt, "Root/U/C"), 5, 105, 140, 90);

    // ScrollBox: children stack vertically and are clipped by the ScrollBox rect.
    const char* scroll = R"json(
    {"schema":"dgps4.ui_screen/1","name":"scroll","root":{"type":"CanvasPanel","name":"Root",
     "visibility":"SelfHitTestInvisible","children":[
      {"type":"ScrollBox","name":"Sc","slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],
       "offsets":[0,0,200,80],"alignment":[0,0]},"children":[
        {"type":"SizeBox","name":"A","width_override":50,"height_override":60},
        {"type":"SizeBox","name":"B","width_override":50,"height_override":40}
      ]}]}})json";
    CHECK_MSG(load_syn(rt, scroll, &err), err);
    check_rect(rect_of(rt, "Root/Sc/A"), 0, 0, 200, 60);
    check_rect(rect_of(rt, "Root/Sc/B"), 0, 60, 200, 40);
    const int a = rt.find_node("Root/Sc/A");
    const int b = rt.find_node("Root/Sc/B");
    CHECK_NEAR(rt.layout().clips[static_cast<std::size_t>(a)].h, 80.0, 0.01);
    CHECK_NEAR(rt.layout().clips[static_cast<std::size_t>(b)].h, 80.0, 0.01);
    CHECK_EQ(rt.hit_test(25.0f, 30.0f), a);
    CHECK_EQ(rt.hit_test(25.0f, 90.0f), -1);
}

TEST_CASE("r06_state_visibility_bindings")
{
    const char* json = R"json(
    {"schema":"dgps4.ui_screen/1","name":"state_vis",
     "state":{"show":false,"mode":"a","count":1},
     "root":{"type":"CanvasPanel","name":"Root","visibility":"SelfHitTestInvisible","children":[
      {"type":"Image","name":"Show","visible_when":"show","tint":"#FFFFFFFF",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,0,10,10],"alignment":[0,0]}},
      {"type":"Image","name":"HideWhenShow","visible_when":"!show","tint":"#FFFFFFFF",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,20,10,10],"alignment":[0,0]}},
      {"type":"Image","name":"ModeA","visible_when":{"var":"mode","eq":"a"},"tint":"#FFFFFFFF",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,40,10,10],"alignment":[0,0]}},
      {"type":"Image","name":"Count2","visible_when":{"var":"count","eq":2},"tint":"#FFFFFFFF",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,60,10,10],"alignment":[0,0]}},
      {"type":"Image","name":"MissingVar","visible_when":"missing","tint":"#FFFFFFFF",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,80,10,10],"alignment":[0,0]}},
      {"type":"Overlay","name":"CollapsedBox","visibility":"Collapsed",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,100,50,50],"alignment":[0,0]},
       "children":[{"type":"Image","name":"CollapsedChild","tint":"#FFFFFFFF"}]},
      {"type":"Overlay","name":"HiddenBox","visibility":"Hidden",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,160,50,50],"alignment":[0,0]},
       "children":[{"type":"Image","name":"HiddenChild","visibility":"Visible","tint":"#FFFFFFFF"}]},
      {"type":"Overlay","name":"HitInvisBox","visibility":"HitTestInvisible",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,220,50,50],"alignment":[0,0]},
       "children":[{"type":"Image","name":"HitInvisChild","visibility":"Visible","tint":"#FFFFFFFF"}]},
      {"type":"Overlay","name":"SelfHitBox","visibility":"SelfHitTestInvisible",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,280,50,50],"alignment":[0,0]},
       "children":[{"type":"Image","name":"SelfHitChild","visibility":"Visible","tint":"#FFFFFFFF"}]},
      {"type":"Overlay","name":"OpacityParent","opacity":0.5,
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,340,100,100],"alignment":[0,0]},
       "children":[{"type":"Image","name":"OpacityChild","opacity":0.5,"tint":"#FFFFFFFF"}]}
    ]}})json";
    ScreenRuntime rt;
    std::string err;
    CHECK_MSG(load_syn(rt, json, &err), err);

    const auto idx = [&rt](const char* path) { return rt.find_node(path); };
    // Binding false behaves as Collapsed.
    CHECK(!rt.is_arranged(idx("Root/Show")));
    CHECK(!rt.is_drawn(idx("Root/Show")));
    CHECK(!rt.is_hit_testable(idx("Root/Show")));
    CHECK(rt.is_hit_testable(idx("Root/HideWhenShow")));
    CHECK(rt.is_arranged(idx("Root/ModeA")));
    CHECK(!rt.is_arranged(idx("Root/Count2")));
    CHECK(!rt.is_arranged(idx("Root/MissingVar")));
    CHECK(!rt.is_arranged(idx("Root/CollapsedBox")));
    CHECK(!rt.is_arranged(idx("Root/CollapsedBox/CollapsedChild")));

    // Hidden: takes layout space, no draw/hit for self or subtree.
    CHECK(rt.is_arranged(idx("Root/HiddenBox")));
    CHECK(!rt.is_drawn(idx("Root/HiddenBox")));
    CHECK(!rt.is_hit_testable(idx("Root/HiddenBox")));
    CHECK(rt.is_arranged(idx("Root/HiddenBox/HiddenChild")));
    CHECK(!rt.is_drawn(idx("Root/HiddenBox/HiddenChild")));
    CHECK(!rt.is_hit_testable(idx("Root/HiddenBox/HiddenChild")));

    // HitTestInvisible: draws self + children, blocks hits for the subtree.
    CHECK(rt.is_arranged(idx("Root/HitInvisBox")));
    CHECK(rt.is_drawn(idx("Root/HitInvisBox")));
    CHECK(!rt.is_hit_testable(idx("Root/HitInvisBox")));
    CHECK(rt.is_drawn(idx("Root/HitInvisBox/HitInvisChild")));
    CHECK(!rt.is_hit_testable(idx("Root/HitInvisBox/HitInvisChild")));

    // SelfHitTestInvisible: blocks self hits, children remain hit-testable.
    CHECK(rt.is_drawn(idx("Root/SelfHitBox")));
    CHECK(!rt.is_hit_testable(idx("Root/SelfHitBox")));
    CHECK(rt.is_drawn(idx("Root/SelfHitBox/SelfHitChild")));
    CHECK(rt.is_hit_testable(idx("Root/SelfHitBox/SelfHitChild")));

    // Effective opacity multiplies down the tree.
    const auto op = [&rt](const char* path) {
        return rt.layout().opacity[static_cast<std::size_t>(rt.find_node(path))];
    };
    CHECK_NEAR(op("Root/OpacityParent"), 0.5, 1e-4);
    CHECK_NEAR(op("Root/OpacityParent/OpacityChild"), 0.25, 1e-4);

    // State transitions.
    CHECK_EQ(rt.state("show").truthy(), false);
    rt.set_state("show", StateValue::make_bool(true));
    CHECK(rt.is_arranged(idx("Root/Show")));
    CHECK(rt.is_hit_testable(idx("Root/Show")));
    CHECK(!rt.is_arranged(idx("Root/HideWhenShow")));
    rt.set_state("mode", StateValue::make_string("b"));
    CHECK(!rt.is_arranged(idx("Root/ModeA")));
    rt.set_state("mode", StateValue::make_string("a"));
    CHECK(rt.is_arranged(idx("Root/ModeA")));
    rt.set_state("count", StateValue::make_number(2));
    CHECK(rt.is_arranged(idx("Root/Count2")));
    rt.set_state("count", StateValue::make_string("2"));  // type mismatch
    CHECK(!rt.is_arranged(idx("Root/Count2")));
    rt.set_state("missing", StateValue::make_bool(true));
    CHECK(rt.is_arranged(idx("Root/MissingVar")));
    rt.clear_state();
    CHECK(rt.state("show").is_null());
    CHECK(!rt.is_arranged(idx("Root/Show")));
    CHECK(rt.is_arranged(idx("Root/HideWhenShow")));
}

TEST_CASE("r06_focus_and_geometric_navigation")
{
    std::string buttons;
    for (int row = 0; row < 3; ++row) {
        for (int col = 0; col < 3; ++col) {
            if (!buttons.empty()) {
                buttons += ",";
            }
            const std::string name = "B" + std::to_string(row) + std::to_string(col);
            buttons += "{\"type\":\"Button\",\"name\":\"" + name + "\",\"focusable\":true,"
                       "\"slot\":{\"class\":\"CanvasPanelSlot\",\"anchors\":[0,0,0,0],"
                       "\"offsets\":[" + std::to_string(100 + col * 220) + "," +
                       std::to_string(100 + row * 120) + ",200,80],\"alignment\":[0,0]}}";
        }
    }
    const std::string json =
        "{\"schema\":\"dgps4.ui_screen/1\",\"name\":\"nav_grid\",\"root\":"
        "{\"type\":\"CanvasPanel\",\"name\":\"Root\",\"children\":[" + buttons + "]}}";
    ScreenRuntime rt;
    std::string err;
    CHECK_MSG(load_syn(rt, json, &err), err);
    CHECK_EQ(rt.focused(), -1);
    CHECK(rt.focus_first());
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path, std::string("Root/B00"));
    CHECK(rt.move_focus(NavDirection::Right));
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path, std::string("Root/B01"));
    CHECK(rt.move_focus(NavDirection::Right));
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path, std::string("Root/B02"));
    CHECK(!rt.move_focus(NavDirection::Right));
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path, std::string("Root/B12"));
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path, std::string("Root/B22"));
    CHECK(!rt.move_focus(NavDirection::Down));
    CHECK(rt.move_focus(NavDirection::Left));
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path, std::string("Root/B21"));
    CHECK(rt.move_focus(NavDirection::Up));
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path, std::string("Root/B11"));
    CHECK(rt.focus_path("Root/B00"));
    CHECK(!rt.move_focus(NavDirection::Left));
    CHECK(!rt.move_focus(NavDirection::Up));
    CHECK(!rt.focus_path("Root/Nope"));
    CHECK(!rt.focus_node(-1));
    CHECK(rt.clear_focus());
    CHECK_EQ(rt.focused(), -1);
    // With nothing focused a direction press focuses the first focusable node.
    CHECK(rt.move_focus(NavDirection::Up));
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path, std::string("Root/B00"));

    // Explicit nav override (including fallback when the override is invalid)
    // and focus loss when a state binding collapses the focused widget.
    const char* override_json = R"json(
    {"schema":"dgps4.ui_screen/1","name":"nav_override","state":{"enabled":true},
     "root":{"type":"CanvasPanel","name":"Root","children":[
      {"type":"Button","name":"A","focusable":true,"on_click":"a","visible_when":"enabled",
       "nav":{"right":"Root/C","down":"Root/Missing","left":"Root/NotFocusable"},
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[100,100,100,50],"alignment":[0,0]}},
      {"type":"Image","name":"NotFocusable","tint":"#808080FF",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[100,300,100,50],"alignment":[0,0]}},
      {"type":"Button","name":"B","focusable":true,"on_click":"b","visible_when":"enabled",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[400,100,100,50],"alignment":[0,0]}},
      {"type":"Button","name":"C","focusable":true,"on_click":"c","visible_when":"enabled",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[100,500,100,50],"alignment":[0,0]}}
    ]}})json";
    CHECK_MSG(load_syn(rt, override_json, &err), err);
    CHECK(rt.focus_path("Root/A"));
    CHECK(rt.move_focus(NavDirection::Right));  // explicit A.right -> C
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path, std::string("Root/C"));
    CHECK(rt.focus_path("Root/A"));
    CHECK(rt.move_focus(NavDirection::Down));  // invalid override falls back to C (geometric)
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path, std::string("Root/C"));
    CHECK(rt.focus_path("Root/A"));
    CHECK(!rt.move_focus(NavDirection::Left));  // override to non-focusable falls back: none left
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path, std::string("Root/A"));
    rt.set_state("enabled", StateValue::make_bool(false));
    CHECK_EQ(rt.focused(), -1);
    CHECK(!rt.focus_first());
    CHECK(!rt.activate());
}

TEST_CASE("r06_pointer_clicks_and_bubbling")
{
    const char* json = R"json(
    {"schema":"dgps4.ui_screen/1","name":"clicks","root":{"type":"CanvasPanel","name":"Root","children":[
      {"type":"Button","name":"BtnA","focusable":true,"on_click":"act_a",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[100,100,200,80],"alignment":[0,0]},
       "children":[{"type":"TextBlock","name":"Label","text":"OK","font_size":24,
                    "slot":{"class":"ButtonSlot","horizontal_alignment":"Center","vertical_alignment":"Center"}}]},
      {"type":"Button","name":"BtnB","focusable":true,"on_click":"act_b",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[400,100,200,80],"alignment":[0,0]}},
      {"type":"Button","name":"HiddenBtn","focusable":true,"on_click":"act_hidden","visibility":"Hidden",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[700,100,200,80],"alignment":[0,0]}},
      {"type":"Image","name":"Area","on_click":"act_area","tint":"#404040FF",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[100,300,100,100],"alignment":[0,0]}}
    ]}})json";
    ScreenRuntime rt;
    std::string err;
    CHECK_MSG(load_syn(rt, json, &err), err);

    // The TextBlock child is the raw hit; clicks bubble to the Button ancestor.
    const int btn_a = rt.find_node("Root/BtnA");
    const int label = rt.find_node("Root/BtnA/Label");
    const int btn_b = rt.find_node("Root/BtnB");
    CHECK_EQ(rt.hit_test(200.0f, 140.0f), label);
    rt.pointer_move(200.0f, 140.0f);
    CHECK_EQ(rt.hovered(), btn_a);

    CHECK(rt.pointer_down(200.0f, 140.0f));
    CHECK_EQ(rt.pressed(), btn_a);
    CHECK_EQ(rt.focused(), btn_a);
    CHECK(rt.pointer_up(200.0f, 140.0f));
    CHECK_EQ(rt.pressed(), -1);
    CHECK_EQ(rt.clicks().size(), static_cast<std::size_t>(1));
    CHECK_EQ(rt.clicks()[0].node, btn_a);
    CHECK_EQ(rt.clicks()[0].path, std::string("Root/BtnA"));
    CHECK_EQ(rt.clicks()[0].action, std::string("act_a"));
    CHECK_EQ(rt.actions().size(), static_cast<std::size_t>(1));

    // Press on A, release on B -> no click.
    CHECK(rt.pointer_down(200.0f, 140.0f));
    CHECK(!rt.pointer_up(450.0f, 140.0f));
    CHECK_EQ(rt.clicks().size(), static_cast<std::size_t>(1));
    CHECK_EQ(rt.focused(), btn_a);  // focus moves on pointer down (to A).
    CHECK_EQ(rt.hovered(), btn_b);

    // Click B.
    CHECK(rt.pointer_down(450.0f, 140.0f));
    CHECK(rt.pointer_up(450.0f, 140.0f));
    CHECK_EQ(rt.clicks().size(), static_cast<std::size_t>(2));
    CHECK_EQ(rt.actions()[1], std::string("act_b"));

    // Non-focusable on_click target still receives clicks but not focus.
    CHECK(rt.pointer_down(120.0f, 320.0f));
    CHECK_EQ(rt.focused(), btn_b);
    CHECK(rt.pointer_up(120.0f, 320.0f));
    CHECK_EQ(rt.clicks().size(), static_cast<std::size_t>(3));
    CHECK_EQ(rt.clicks()[2].action, std::string("act_area"));

    // Secondary button requires matching press/release button.
    CHECK(rt.pointer_down(450.0f, 140.0f, PointerButton::Secondary));
    CHECK(!rt.pointer_up(450.0f, 140.0f, PointerButton::Primary));
    CHECK_EQ(rt.clicks().size(), static_cast<std::size_t>(3));
    CHECK(rt.pointer_down(450.0f, 140.0f, PointerButton::Secondary));
    CHECK(rt.pointer_up(450.0f, 140.0f, PointerButton::Secondary));
    CHECK_EQ(rt.clicks().size(), static_cast<std::size_t>(4));
    CHECK(rt.clicks()[3].button == PointerButton::Secondary);

    // Keyboard-style activate on the focused button.
    CHECK(rt.focus_path("Root/BtnA"));
    CHECK(rt.activate());
    CHECK_EQ(rt.actions().back(), std::string("act_a"));

    // Hidden button never receives pointer hits (root CanvasPanel catches it).
    const int hidden = rt.find_node("Root/HiddenBtn");
    CHECK(!rt.is_drawn(hidden));
    CHECK(rt.hit_test(800.0f, 140.0f) != hidden);
    rt.pointer_down(800.0f, 140.0f);
    CHECK(rt.pressed() != hidden);
    rt.pointer_up(800.0f, 140.0f);
    CHECK_EQ(rt.clicks().back().action, std::string(""));

    // Press with no hit clears the pressed state.
    ScreenRuntime masked;
    CHECK_MSG(load_syn(masked, R"json(
    {"schema":"dgps4.ui_screen/1","name":"masked","root":{"type":"CanvasPanel","name":"Root",
     "visibility":"SelfHitTestInvisible","children":[
      {"type":"Button","name":"B","focusable":true,"on_click":"b",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[10,10,50,50],"alignment":[0,0]}}
    ]}})json", &err), err);
    CHECK(!masked.pointer_down(500.0f, 500.0f));
    CHECK_EQ(masked.pressed(), -1);
    masked.clear_events();
    CHECK(masked.actions().empty());
    CHECK(masked.clicks().empty());
}

TEST_CASE("r06_text_measure_override_and_wrap")
{
    const char* json = R"json(
    {"schema":"dgps4.ui_screen/1","name":"text","root":{"type":"CanvasPanel","name":"Root","children":[
      {"type":"TextBlock","name":"T1","text":"Hello","font_size":24,"color":"#FF8040FF",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[10,10,0,0],
               "alignment":[0,0],"auto_size":true}},
      {"type":"TextBlock","name":"T2","text":"W","font_size":24,
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[10,100,0,0],
               "alignment":[0,0],"auto_size":true}},
      {"type":"TextBlock","name":"Wrap","text":"one two three four five six seven eight nine",
       "font_size":24,"wrap":true,"wrap_at":120,
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[10,200,0,0],
               "alignment":[0,0],"auto_size":true}}
    ]}})json";
    ScreenRuntime rt;
    std::string err;
    CHECK_MSG(load_syn(rt, json, &err), err);
    const int t1 = rt.find_node("Root/T1");
    const int t2 = rt.find_node("Root/T2");
    const int wrap = rt.find_node("Root/Wrap");
    const UIRect r1 = rt.node_rect(t1);
    const UIRect r2 = rt.node_rect(t2);
    CHECK_GT(r1.w, r2.w);
    CHECK(r1.h > 0.0f);
    CHECK_EQ(rt.node_text(t1), std::string("Hello"));
    CHECK_NEAR(rt.layout().rects[static_cast<std::size_t>(t1)].x, 10.0, 0.01);
    CHECK_NEAR(rt.layout().rects[static_cast<std::size_t>(t2)].y, 100.0, 0.01);

    const UIRect wrap_rect = rt.node_rect(wrap);
    CHECK(wrap_rect.w <= 120.0f + 0.01f);
    CHECK_GT(wrap_rect.w, 0.0f);
    CHECK_GT(wrap_rect.h, r1.h * 1.8f);  // at least two lines

    // set_text remeasures auto-sized layout; clear_text restores the original.
    CHECK(rt.set_text("Root/T1", "Hi"));
    CHECK_GT(rt.node_rect(t1).w, 0.0f);
    CHECK_LT(rt.node_rect(t1).w, r1.w);
    CHECK_EQ(rt.node_text(t1), std::string("Hi"));
    CHECK(rt.clear_text("Root/T1"));
    CHECK_EQ(rt.node_text(t1), std::string("Hello"));
    CHECK_NEAR(rt.node_rect(t1).w, r1.w, 0.01);
    CHECK(!rt.clear_text("Root/T1"));
    CHECK(!rt.set_text("Root/Missing", "x"));
    CHECK(!rt.clear_text("Root/Missing"));
}

TEST_CASE("r06_screen_renderer_pixels_and_determinism")
{
    const char* json = R"json(
    {"schema":"dgps4.ui_screen/1","name":"render_basic","design_size":[200,100],
     "root":{"type":"CanvasPanel","name":"Root","visibility":"SelfHitTestInvisible","children":[
      {"type":"Image","name":"Bg","tint":"#204060FF",
       "slot":{"class":"CanvasPanelSlot","anchors":{"min":[0,0],"max":[1,1]},"offsets":[0,0,0,0],"alignment":[0,0]}},
      {"type":"Image","name":"Fade","tint":"#FFFFFFFF","opacity":0.5,
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,0,50,50],"alignment":[0,0]}},
      {"type":"Image","name":"Invisible","tint":"#FFFFFF20","opacity":0.0,
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[60,0,20,20],"alignment":[0,0]}},
      {"type":"Slider","name":"S","value":0.25,"bar_color":"#CCCCCCFF","handle_color":"#FF0000FF",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[20,35,100,10],"alignment":[0,0]}},
      {"type":"ProgressBar","name":"Bar","percent":0.5,
       "brushes":{"background":{"tint":"#203040"},"fill":{"tint":"#E0A030"}},
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[20,60,100,20],"alignment":[0,0]}},
      {"type":"TextBlock","name":"Title","text":"HI","font_size":24,"color":"#FFFFFFFF",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[120,10,0,0],"alignment":[0,0],"auto_size":true}},
      {"type":"BackgroundBlur","name":"Blur","blur":20,
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[150,60,30,15],"alignment":[0,0]}},
      {"type":"Button","name":"Btn","focusable":true,"on_click":"go",
       "brushes":{"normal":{"tint":"#303030"},"hovered":{"tint":"#506070"},"pressed":{"tint":"#A0B0C0"}},
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[120,70,60,25],"alignment":[0,0]}}
    ]}})json";
    ScreenRuntime rt;
    std::string err;
    CHECK_MSG(load_syn(rt, json, &err), err);
    CHECK_EQ(rt.find_node("Root/Btn"), 8);  // 7 children before Btn -> index 8
    CHECK(rt.focus_first());
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path, std::string("Root/Btn"));

    SoftwareQuadSink sink(200, 100, 0x101018FF);
    ScreenRenderer renderer(sink);
    RenderOptions opts;
    CHECK(renderer.render(rt, opts));
    const RenderStats st = renderer.stats();
    CHECK_GT(st.solid_quads, static_cast<uint32_t>(0));
    CHECK_EQ(st.focus_outlines, static_cast<uint32_t>(1));
    CHECK_GE(st.text_blocks, static_cast<uint32_t>(1));
    CHECK_GT(st.text_quads, static_cast<uint32_t>(0));
    CHECK_EQ(st.placeholder_quads, static_cast<uint32_t>(0));

    // Base background and alpha-blended overlay.
    check_rgb(pixel_at(sink, 10, 92), 0x20, 0x40, 0x60, 0);
    check_rgb(pixel_at(sink, 25, 25), 144, 160, 176, 2);
    // Invisible image (opacity 0) has no effect.
    check_rgb(pixel_at(sink, 70, 10), 0x20, 0x40, 0x60, 0);
    // Slider bar and handle.
    check_rgb(pixel_at(sink, 25, 40), 0xCC, 0xCC, 0xCC, 0);
    check_rgb(pixel_at(sink, 46, 40), 0xFF, 0x00, 0x00, 0);
    // ProgressBar fill (left half) and background (right half).
    check_rgb(pixel_at(sink, 30, 70), 0xE0, 0xA0, 0x30, 0);
    check_rgb(pixel_at(sink, 100, 70), 0x20, 0x30, 0x40, 0);
    // Focused button shows the hovered brush plus the focus outline.
    check_rgb(pixel_at(sink, 150, 85), 0x50, 0x60, 0x70, 0);
    check_rgb(pixel_at(sink, 150, 70), 0xFF, 0xD0, 0x40, 1);
    // Blur placeholder darkens the background.
    const Rgba blur = pixel_at(sink, 165, 67);
    CHECK(blur.r < 0x20 && blur.g < 0x40 && blur.b < 0x60);
    // Text "HI" produced bright pixels near (120,10).
    int bright = 0;
    for (int y = 10; y < 45; ++y) {
        for (int x = 120; x < 185; ++x) {
            const Rgba c = pixel_at(sink, x, y);
            if (c.r > 200 && c.g > 200 && c.b > 200) {
                ++bright;
            }
        }
    }
    CHECK_GT(bright, 0);
    const std::vector<int> order = rt.paint_order();
    CHECK_EQ(order.empty(), false);
    (void)order;

    // Without focus the button uses its normal brush and no outline is drawn.
    CHECK(rt.clear_focus());
    sink.clear(0x101018FF);
    CHECK(renderer.render(rt, opts));
    check_rgb(pixel_at(sink, 150, 85), 0x30, 0x30, 0x30, 0);
    CHECK_EQ(renderer.stats().focus_outlines, static_cast<uint32_t>(0));

    // Hover and press swap the Button brush; hovered text state is handled by
    // the renderer via the focused/hovered button context.
    rt.pointer_move(150.0f, 82.0f);
    CHECK_EQ(rt.hovered(), rt.find_node("Root/Btn"));
    sink.clear(0x101018FF);
    CHECK(renderer.render(rt, opts));
    check_rgb(pixel_at(sink, 150, 85), 0x50, 0x60, 0x70, 0);

    CHECK(rt.pointer_down(150.0f, 82.0f));
    sink.clear(0x101018FF);
    CHECK(renderer.render(rt, opts));
    check_rgb(pixel_at(sink, 150, 85), 0xA0, 0xB0, 0xC0, 0);
    CHECK(rt.pointer_up(150.0f, 82.0f));
    CHECK_EQ(rt.actions().size(), static_cast<std::size_t>(1));
    CHECK_EQ(rt.actions()[0], std::string("go"));

    // Focus outline can be disabled.
    RenderOptions no_focus = opts;
    no_focus.draw_focus_outline = false;
    sink.clear(0x101018FF);
    CHECK(renderer.render(rt, no_focus));
    CHECK_EQ(renderer.stats().focus_outlines, static_cast<uint32_t>(0));
    const Rgba top_edge = pixel_at(sink, 150, 70);
    CHECK(!(top_edge.r == 0xFF && top_edge.g == 0xD0 && top_edge.b == 0x40));

    // Re-render is byte deterministic, including a second fresh runtime.
    rt.release_textures(sink);
    sink.clear(0x101018FF);
    CHECK(renderer.render(rt, opts));
    const uint64_t hash_a = sink.fnv1a64();

    ScreenRuntime rt2;
    CHECK_MSG(load_syn(rt2, json, &err), err);
    CHECK(rt2.focus_first());
    SoftwareQuadSink sink2(200, 100, 0x101018FF);
    ScreenRenderer renderer2(sink2);
    CHECK(renderer2.render(rt2, opts));
    const uint64_t hash_b = sink2.fnv1a64();
    CHECK_EQ(hash_a, hash_b);
    rt2.release_textures(sink2);
}

TEST_CASE("r06_renderer_placeholders_and_text_colors")
{
    const char* json = R"json(
    {"schema":"dgps4.ui_screen/1","name":"placeholder","design_size":[64,64],
     "root":{"type":"CanvasPanel","name":"Root","visibility":"SelfHitTestInvisible","children":[
      {"type":"Image","name":"Img","brush":"/Game/Test/T_PlaceholderA",
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,0,64,64],"alignment":[0,0]}},
      {"type":"Button","name":"Btn","focusable":true,"on_click":"b",
       "text_colors":{"default":"#FFFFFFFF","navigated":"#FF0000FF"},
       "brushes":{"normal":{"tint":"#000000FF"}},
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,40,64,20],"alignment":[0,0]},
       "children":[{"type":"TextBlock","name":"T","text":"X","font_size":24,
                    "slot":{"class":"ButtonSlot"}}]}
    ]}})json";
    ScreenRuntime rt;
    std::string err;
    CHECK_MSG(load_syn(rt, json, &err), err);
    rt.set_viewport(64.0f, 64.0f);
    CHECK(rt.focus_first());
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path, std::string("Root/Btn"));

    SoftwareQuadSink sink(64, 64, 0x000000FF);
    ScreenRenderer renderer(sink);
    RenderOptions opts;
    opts.draw_focus_outline = false;
    CHECK(renderer.render(rt, opts));
    CHECK_EQ(renderer.stats().placeholder_quads, static_cast<uint32_t>(1));
    const uint64_t hash_focused = sink.fnv1a64();
    const Rgba focused_px = pixel_at(sink, 5, 5);
    const auto count_matching = [&sink](int rmin, int rmax, int gmin, int gmax, int bmin,
                                        int bmax) {
        int count = 0;
        for (int y = 0; y < 64; ++y) {
            for (int x = 0; x < 64; ++x) {
                const Rgba c = pixel_at(sink, x, y);
                if (c.r >= rmin && c.r <= rmax && c.g >= gmin && c.g <= gmax && c.b >= bmin &&
                    c.b <= bmax) {
                    ++count;
                }
            }
        }
        return count;
    };
    CHECK_GT(count_matching(200, 255, 0, 40, 0, 40), 0);  // navigated red text

    // Different resource path -> different deterministic placeholder color.
    std::string json_b = json;
    const std::string from = "/Game/Test/T_PlaceholderA";
    json_b.replace(json_b.find(from), from.size(), "/Game/Test/T_PlaceholderB");
    ScreenRuntime rt_b;
    CHECK_MSG(load_syn(rt_b, json_b, &err), err);
    rt_b.set_viewport(64.0f, 64.0f);
    SoftwareQuadSink sink_b(64, 64, 0x000000FF);
    ScreenRenderer renderer_b(sink_b);
    CHECK(renderer_b.render(rt_b, opts));
    const Rgba other_px = pixel_at(sink_b, 5, 5);
    CHECK(!(focused_px.r == other_px.r && focused_px.g == other_px.g &&
            focused_px.b == other_px.b));

    // Without focus the button shows TextDefaultColor (white); hovering switches
    // to TextNavigatedColor again and reproduces the focused render exactly
    // because focus outlines are disabled in this test.
    CHECK(rt.clear_focus());
    sink.clear(0x000000FF);
    CHECK(renderer.render(rt, opts));
    const uint64_t hash_default = sink.fnv1a64();
    CHECK_NE(hash_focused, hash_default);
    CHECK_EQ(count_matching(200, 255, 0, 40, 0, 40), 0);
    CHECK_GT(count_matching(200, 255, 200, 255, 200, 255), 0);  // default white text

    rt.pointer_move(32.0f, 50.0f);
    CHECK_EQ(rt.hovered(), rt.find_node("Root/Btn"));
    sink.clear(0x000000FF);
    CHECK(renderer.render(rt, opts));
    CHECK_EQ(sink.fnv1a64(), hash_focused);
    rt.release_textures(sink);
    rt_b.release_textures(sink_b);
}


TEST_CASE("r06_fit_textblock_solver_passes_and_culture")
{
    const char* json = R"json(
    {"schema":"dgps4.ui_screen/1","name":"fit","design_size":[400,120],
     "root":{"type":"CanvasPanel","name":"Root","children":[
      {"type":"TextBlock","name":"Fit","text":"ABCDEFGHIJKLMNOPQRST","font_size":24,
       "fit_text":true,
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,0,300,25.25],
               "alignment":[0,0]}}
    ]}})json";
    ScreenRuntime rt;
    std::string err;
    CHECK_MSG(load_syn(rt, json, &err), err);
    rt.set_viewport(400.0f, 120.0f);
    const int idx = rt.find_node("Root/Fit");
    CHECK(idx >= 0);
    CHECK_EQ(rt.language(), std::string("en"));

    FitLayout f = rt.layout().fits[static_cast<std::size_t>(idx)];
    CHECK(f.solved);
    CHECK(f.ok);
    CHECK(f.has_mode);
    CHECK_EQ(f.mode, 1);  // pass0 (lower 25.6) cannot fit height 24.25 -> pass1 wrap
    CHECK(f.wrap);
    CHECK_NEAR(f.scale_px, 24.0f, 1e-4f);
    CHECK_NEAR(f.wrap_width, 299.0f, 1e-4f);

    // Culture in NoWrapPreferredLanguages ("ja", "zh" default) deepens pass0
    // to MinScale (19.2 px), so no-wrap succeeds at the same 24 px in mode 0.
    rt.set_language("ja");
    f = rt.layout().fits[static_cast<std::size_t>(idx)];
    CHECK(f.solved && f.ok);
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(idx)].path, std::string("Root/Fit"));
    CHECK_EQ(f.mode, 0);
    CHECK(!f.wrap);
    CHECK_NEAR(f.scale_px, 24.0f, 1e-4f);

    rt.set_language("zh-Hans");
    f = rt.layout().fits[static_cast<std::size_t>(idx)];
    CHECK_EQ(f.mode, 0);
    CHECK(!f.wrap);

    rt.set_language("th");
    f = rt.layout().fits[static_cast<std::size_t>(idx)];
    CHECK_EQ(f.mode, 1);
    CHECK(f.wrap);

    rt.set_language("en");
    f = rt.layout().fits[static_cast<std::size_t>(idx)];
    CHECK_EQ(f.mode, 1);

    // Per-widget language override adds "th" to the no-wrap preference list.
    const char* json_th = R"json(
    {"schema":"dgps4.ui_screen/1","name":"fit_th","design_size":[400,120],
     "root":{"type":"CanvasPanel","name":"Root","children":[
      {"type":"TextBlock","name":"Fit","text":"ABCDEFGHIJKLMNOPQRST","font_size":24,
       "fit_text":true,"no_wrap_preferred_languages":["th"],
       "no_wrap_min_scale":0.8,"fit_min_scale":0.6,
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,0,300,25.25],
               "alignment":[0,0]}}
    ]}})json";
    ScreenRuntime rt_th;
    CHECK_MSG(load_syn(rt_th, json_th, &err), err);
    rt_th.set_viewport(400.0f, 120.0f);
    const WidgetNode& tn = rt_th.model().nodes[static_cast<std::size_t>(rt_th.find_node("Root/Fit"))];
    CHECK_EQ(tn.text.fit_no_wrap_preferred_languages.size(), static_cast<std::size_t>(1));
    CHECK_EQ(tn.text.fit_no_wrap_preferred_languages[0], std::string("th"));
    rt_th.set_language("th");
    CHECK_EQ(rt_th.layout().fits[static_cast<std::size_t>(rt_th.find_node("Root/Fit"))].mode, 0);
    rt_th.set_language("ja");
    CHECK_EQ(rt_th.layout().fits[static_cast<std::size_t>(rt_th.find_node("Root/Fit"))].mode, 1);

    // line_height 0.8 shrinks line boxes so pass0 fits at 29.5 px, no wrap.
    const char* json_lh = R"json(
    {"schema":"dgps4.ui_screen/1","name":"fit_lh","design_size":[400,120],
     "root":{"type":"CanvasPanel","name":"Root","children":[
      {"type":"TextBlock","name":"Fit","text":"ABCDEFGHIJKLMNOPQRST","font_size":24,
       "fit_text":true,"line_height":0.8,
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,0,300,25.25],
               "alignment":[0,0]}}
    ]}})json";
    ScreenRuntime rt_lh;
    CHECK_MSG(load_syn(rt_lh, json_lh, &err), err);
    rt_lh.set_viewport(400.0f, 120.0f);
    const FitLayout flh = rt_lh.layout().fits[static_cast<std::size_t>(rt_lh.find_node("Root/Fit"))];
    CHECK(flh.solved && flh.ok);
    CHECK_EQ(flh.mode, 0);
    CHECK(!flh.wrap);
    CHECK_NEAR(flh.scale_px, 29.5f, 1e-4f);
}

TEST_CASE("r06_fit_textblock_justify_vertical_alignment_and_no_fit")
{
    // Justify: centered single-line fit shifts glyphs right by ~30 px.
    const auto render_first_quad_x = [](const char* justify) {
        const std::string json = std::string(R"json(
        {"schema":"dgps4.ui_screen/1","name":"fit_j","design_size":[400,120],
         "root":{"type":"CanvasPanel","name":"Root","children":[
          {"type":"TextBlock","name":"Fit","text":"ABCDEFGHIJKLMNOPQRST","font_size":24,
           "fit_text":true,"justify":")json") + justify + R"json(",
           "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,0,300,25.25],
                   "alignment":[0,0]}}
        ]}})json";
        ScreenRuntime rt;
        std::string err;
        CHECK_MSG(load_syn(rt, json, &err), err);
        rt.set_viewport(400.0f, 120.0f);
        SoftwareQuadSink inner(400, 120, 0x000000FFu);
        testhelpers::RecordingSink rec(inner);
        ScreenRenderer renderer(rec);
        RenderOptions opts;
        opts.draw_focus_outline = false;
        CHECK(renderer.render(rt, opts));
        CHECK(!rec.quads.empty());
        const float x = rec.quads.front().x;
        rt.release_textures(inner);
        return x;
    };
    const float left_x = render_first_quad_x("left");
    const float center_x = render_first_quad_x("center");
    CHECK_NEAR(center_x - left_x, 30.0f, 2.0f);

    // FitVerticalAlignment: default 2 = Center; VAlign_Top (0) moves text up by
    // (80 - 32) / 2 = 24 px for a 32 px block in an 80 px box.
    const auto render_first_quad_y = [](const char* fit_align_json) {
        const std::string json = std::string(R"json(
        {"schema":"dgps4.ui_screen/1","name":"fit_v","design_size":[400,120],
         "root":{"type":"CanvasPanel","name":"Root","children":[
          {"type":"TextBlock","name":"Fit","text":"AB","font_size":24,
           "fit_text":true)json") + fit_align_json + R"json(,
           "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,0,300,80],
                   "alignment":[0,0]}}
        ]}})json";
        ScreenRuntime rt;
        std::string err;
        CHECK_MSG(load_syn(rt, json, &err), err);
        rt.set_viewport(400.0f, 120.0f);
        const FitLayout f = rt.layout().fits[static_cast<std::size_t>(rt.find_node("Root/Fit"))];
        CHECK(f.solved && f.ok);
        CHECK_EQ(f.mode, 0);
        CHECK_NEAR(f.scale_px, 32.0f, 1e-4f);
        SoftwareQuadSink inner(400, 120, 0x000000FFu);
        testhelpers::RecordingSink rec(inner);
        ScreenRenderer renderer(rec);
        RenderOptions opts;
        opts.draw_focus_outline = false;
        CHECK(renderer.render(rt, opts));
        CHECK(!rec.quads.empty());
        const float y = rec.quads.front().y;
        rt.release_textures(inner);
        return y;
    };
    const float default_y = render_first_quad_y("");
    const float top_y = render_first_quad_y(R"(,"fit_vertical_alignment":"VAlign_Top")");
    CHECK_NEAR(default_y - top_y, 24.0f, 2.0f);

    // No-fit fallback: 2 px tall box -> solver fails mode 2; renderer still
    // draws at base size wrapped to the box width (documented hypothesis).
    const char* json_nofit = R"json(
    {"schema":"dgps4.ui_screen/1","name":"fit_nofit","design_size":[400,120],
     "root":{"type":"CanvasPanel","name":"Root","children":[
      {"type":"TextBlock","name":"Fit","text":"ABCDEFGHIJKLMNOPQRST","font_size":24,
       "fit_text":true,
       "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],"offsets":[0,0,300,2],
               "alignment":[0,0]}}
    ]}})json";
    ScreenRuntime rt;
    std::string err;
    CHECK_MSG(load_syn(rt, json_nofit, &err), err);
    rt.set_viewport(400.0f, 120.0f);
    const int idx = rt.find_node("Root/Fit");
    const FitLayout f = rt.layout().fits[static_cast<std::size_t>(idx)];
    CHECK(f.solved);
    CHECK(!f.ok);
    CHECK(f.has_mode);
    CHECK_EQ(f.mode, 2);
    CHECK(!f.remeasured);
    SoftwareQuadSink inner(400, 120, 0x000000FFu);
    testhelpers::RecordingSink rec(inner);
    ScreenRenderer renderer(rec);
    RenderOptions opts;
    opts.draw_focus_outline = false;
    CHECK(renderer.render(rt, opts));
    CHECK(!rec.quads.empty());
    rt.release_textures(inner);
}
