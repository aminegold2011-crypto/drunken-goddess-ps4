#include "dg/story/recovered_bcs_presentation_handlers.hpp"

#include <cstring>
#include <utility>

namespace dg {
namespace story {
namespace recovered_bcs_presentation {

namespace {

float f32_from_bits(uint32_t bits) {
  float value = 0.0f;
  std::memcpy(&value, &bits, sizeof(value));
  return value;
}

uint32_t f32_to_bits(float value) {
  uint32_t bits = 0;
  std::memcpy(&bits, &value, sizeof(bits));
  return bits;
}

constexpr uint64_t kFnGlobal = 0x144cee190;        // global singleton(0)
constexpr uint64_t kFnGlobalInit = 0x1413ee610;    // init field +0x118
constexpr uint64_t kFnMakeRef = 0x144b64f60;       // FName/field -> ref
constexpr uint64_t kFnResolveNamed = 0x144d61f60;  // named object resolve
constexpr uint64_t kFnMakeEmptyRef = 0x141178c10;  // empty ref builder
constexpr uint64_t kFnFree = 0x1411c4430;          // temp/array free
constexpr uint64_t kFnWeakA = 0x143dbe0a0;         // weak actor/candidate
constexpr uint64_t kFnWeakSubLevel = 0x144d0c9b0;  // weak sublevel candidate
constexpr uint64_t kFnWeakUi = 0x144ce4b10;        // weak UI candidate
constexpr uint64_t kFnWeakScreen = 0x144ce6800;    // weak screen candidate
constexpr uint64_t kFnWeakOverkill = 0x144d0a140;  // weak overkill candidate
constexpr uint64_t kFnTypeUi = 0x142f1e400;        // UI instanced type
constexpr uint64_t kFnTypeEffect = 0x1447e33d0;    // effect instanced type
constexpr uint64_t kFnInstanced = 0x144484390;     // instanced struct resolve
constexpr uint64_t kFnUiComponent = 0x142f072e0;   // world+0x9e8 component lookup
constexpr uint64_t kFnWaitPred = 0x144d56750;      // base Wait predicate
constexpr uint64_t kFnWhiteOutCont = 0x144d56700;  // whiteout non-yield cont
constexpr uint64_t kFnArmTimer = 0x144d563d0;      // arm wait timer
constexpr uint64_t kFnWhiteOutComp = 0x144d8ee50;  // whiteout component
constexpr uint64_t kFnDelegateAlloc = 0x141166460; // delegate alloc
constexpr uint64_t kFnDelegateCtx = 0x141168230;   // capture context
constexpr uint64_t kFnDelegateBind = 0x141502df0;  // bind command
constexpr uint64_t kFnWhiteOutRun = 0x144d5ca30;   // run whiteout
constexpr uint64_t kFnGlowShow = 0x144d5c940;
constexpr uint64_t kFnScreenShow = 0x144d5dd50;
constexpr uint64_t kFnScreenHide = 0x144d5dd20;
constexpr uint64_t kFnGlowHide = 0x144d5c910;
constexpr uint64_t kFnNoiseShow = 0x144d5c9e0;
constexpr uint64_t kFnNoiseHide = 0x144d5c920;
constexpr uint64_t kFnFadeHide = 0x144d5c930;
constexpr uint64_t kFnLookupFast = 0x144d61d40;
constexpr uint64_t kFnLookupFallback = 0x144d61c90;
constexpr uint64_t kFnLookupAlive = 0x144d61bc0;
constexpr uint64_t kFnLookupHasName = 0x144d61e60;
constexpr uint64_t kFnLookupSetText = 0x144d61ee0;
constexpr uint64_t kFnFramePlayOut = 0x144cf5330;
constexpr uint64_t kFnInputHide = 0x144e4bb80;
constexpr uint64_t kFnInputShow = 0x144e4bd30;
constexpr uint64_t kFnInputShowFlag = 0x144e4bd20;
constexpr uint64_t kFnTextSet = 0x144cf5500;
constexpr uint64_t kFnOverkillReset = 0x144e762c0;
constexpr uint64_t kFnOverkillApply = 0x144e76380;
constexpr uint64_t kFnOverkillHide = 0x144e76320;
constexpr uint64_t kFnHudEnumerate = 0x143dcc070;  // enumerate widgets
constexpr uint64_t kFnHudInit = 0x1413e9c20;       // create init object
constexpr uint64_t kFnHudZOrder = 0x143dc4f40;     // set ZOrder
constexpr uint64_t kFnSubPrep = 0x144d6fc40;
constexpr uint64_t kFnSubObj = 0x144d702e0;
constexpr uint64_t kFnSubWaitFlag = 0x142a06b30;
constexpr uint64_t kFnSubState = 0x1429fb590;
constexpr uint64_t kFnSubRegister = 0x144d6fbd0;
constexpr uint64_t kFnSpawnRun = 0x14475d590;
constexpr uint64_t kFnSpawnName = 0x1412bc710;
constexpr uint64_t kFnStopId = 0x141474ff0;
constexpr uint64_t kFnStopCtx = 0x14462c410;
constexpr uint64_t kFnStopQuery = 0x1414f3910;
constexpr uint64_t kFnStopOwner = 0x142629a30;
constexpr uint64_t kFnStopNameMatch = 0x1423f3900;

constexpr uint64_t kStrHideInputGuide = 0x147938fd0;
constexpr uint64_t kStrShowInputGuide = 0x147939480;
constexpr uint64_t kStrHideFrame = 0x147938fb8;
constexpr uint64_t kStrChobiPlayOut = 0x1478a7128;
constexpr uint64_t kStrShowOverkill = 0x1479396a8;
constexpr uint64_t kStrHideOverkill = 0x1479396d0;
constexpr uint64_t kStrShowBlackBelt = 0x147939270;
constexpr uint64_t kStrBlackBeltWidget = 0x147939290;
constexpr uint64_t kStrChobiSetText = 0x1478a8a10;
constexpr uint64_t kStrShowMainGameHud = 0x147939688;
constexpr uint64_t kStrShowSubLevel = 0x1479389c8;
constexpr uint64_t kStrHideSubLevel = 0x1479389a8;

Arg cmd_bytes(const CommandBytes& cmd, std::size_t offset, uint32_t size) {
  Arg a = Arg::bytes(cmd.bytes.data() + offset, size);
  return a;
}

// Registry path shared by HideInputGuide, ShowInputGuide, HideFrame,
// ShowOverkillBonus and ShowBlackBelt.  All stack offsets are observed
// post-prologue displacements (ShowInputGuide's rbp-relative slots are
// normalised to rsp displacements).
Handle resolve_named(Host& host, uint32_t field_off, uint64_t name_va,
                     const char* name, uint32_t ref_fast, uint32_t ref_slow,
                     uint32_t out_off, uint32_t temp_fast, uint32_t temp_slow) {
  const Handle global = host.call(kFnGlobal, {Arg::u32(0)}).as_handle();
  if (host.load_u64(global, 0x118) == kNull) {
    host.call(kFnGlobalInit, {Arg::handle(global)});
  }
  const Handle registry = host.load_u64(global, 0x118);
  if (registry != kNull) {
    host.call(kFnMakeRef, {Arg::local_ptr(ref_fast),
                           Arg::field_ptr(registry, field_off)});
    host.call(kFnResolveNamed,
              {Arg::local_ptr(out_off), Arg::local_ptr(ref_fast),
               Arg::string_literal(name_va, name)});
    const Handle temp = host.stack_load_u64(temp_fast);
    if (temp != kNull) {
      host.call(kFnFree, {Arg::handle(temp)});
    }
  } else {
    host.call(kFnMakeEmptyRef, {Arg::local_ptr(ref_slow)});
    host.call(kFnResolveNamed,
              {Arg::local_ptr(out_off), Arg::local_ptr(ref_slow),
               Arg::string_literal(name_va, name)});
    const Handle temp = host.stack_load_u64(temp_slow);
    if (temp != kNull) {
      host.call(kFnFree, {Arg::handle(temp)});
    }
  }
  return host.stack_load_u64(out_off);
}

bool alive_weak(Host& host, Handle object, uint64_t weak_va) {
  const Handle weak = host.call(weak_va, {Arg::u32(0)}).as_handle();
  return weak != kNull && host.weak_object_matches(object, weak);
}

// Shared InputGuide prefix: registry resolve + three weak gates.
Handle resolve_input_guide(Host& host, bool show) {
  const uint32_t out = show ? 0x98u : 0x88u;
  const Handle obj =
      resolve_named(host, 0x1f8, show ? kStrShowInputGuide : kStrHideInputGuide,
                    show ? "ShowInputGuide" : "HideInputGuide", 0x48, 0x20, out,
                    0x60, 0x38);
  if (obj == kNull) return kNull;
  if (!alive_weak(host, obj, kFnWeakA)) return kNull;
  const Handle reload = host.stack_load_u64(out);
  if (reload == kNull) return kNull;
  const Handle weak2 = host.call(kFnWeakA, {Arg::u32(0)}).as_handle();
  Handle selected = kNull;
  if (weak2 != kNull && host.weak_object_matches(reload, weak2)) {
    selected = reload;
  }
  const Handle weak3 = host.call(kFnWeakSubLevel, {Arg::u32(0)}).as_handle();
  if (weak3 == kNull) return kNull;
  if (!host.weak_object_matches(selected, weak3)) return kNull;
  return reload;
}

// world -> weak component gate used by noise/glow/screen/whiteout hides.
Handle resolve_ui_component(const CommandBytes& cmd, Host& host,
                            uint64_t weak_va) {
  const Handle world = host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
  if (world == kNull) return kNull;
  Handle weak = host.call(weak_va, {Arg::u32(0)}).as_handle();
  if (weak != kNull) {
    const Handle weak2 = host.call(weak_va, {Arg::u32(0)}).as_handle();
    if (weak2 == kNull || !host.weak_object_matches(weak, weak2)) {
      weak = kNull;
    }
  }
  return host.call(kFnUiComponent,
                   {Arg::field_ptr(world, 0x9e8), Arg::handle(weak)})
      .as_handle();
}

bool execute_impl(std::string_view name, const CommandBytes& cmd, Host& host) {
  if (name == "BCS_ChobiCommand_HideInputGuide") {
    const Handle obj = resolve_input_guide(host, false);
    if (obj == kNull) return false;
    const Handle world =
        host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
    const Handle found =
        host.call(kFnLookupFast,
                  {Arg::handle(world), Arg::local_ptr(0x90),
                   Arg::string_literal(kStrHideInputGuide, "HideInputGuide")})
            .as_handle();
    if (found != kNull) host.call(kFnInputHide, {Arg::handle(found)});
    return false;
  }
  if (name == "BCS_ChobiCommand_ShowInputGuide") {
    const Handle obj = resolve_input_guide(host, true);
    if (obj == kNull) return false;
    Handle world = host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
    Handle target =
        host.call(kFnLookupFast,
                  {Arg::handle(world), Arg::local_ptr(0xa0),
                   Arg::string_literal(kStrShowInputGuide, "ShowInputGuide")})
            .as_handle();
    if (target == kNull) {
      world = host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
      target =
          host.call(kFnLookupFallback,
                    {Arg::handle(world), Arg::local_ptr(0xa0),
                     Arg::string_literal(kStrShowInputGuide, "ShowInputGuide")})
              .as_handle();
      if (target == kNull) return false;
      if (!host.call(kFnLookupAlive,
                     {Arg::handle(target),
                      Arg::string_literal(kStrShowInputGuide, "ShowInputGuide")})
               .as_bool()) {
        return false;
      }
    }
    host.call(kFnInputShow,
              {Arg::handle(target), Arg::u8(cmd.u8(0x98)), Arg::cmd_ptr(0xa0)});
    host.call(kFnInputShowFlag, {Arg::handle(target), Arg::u8(cmd.u8(0xb0))});
    return false;
  }
  if (name == "BCS_ChobiCommand_ShowNoise") {
    const Handle component = resolve_ui_component(cmd, host, kFnWeakUi);
    if (component == kNull) return false;
    const float fps = cmd.f32(0xa0);
    const float opacity = cmd.f32(0x9c);
    const bool wait = host.call(kFnWaitPred, {Arg::command()}).as_bool();
    const float duration = wait ? 0.0f : cmd.f32(0x98);
    host.call(kFnNoiseShow, {Arg::handle(component), Arg::f32(duration),
                             Arg::f32(opacity), Arg::f32(fps)});
    return false;
  }
  if (name == "BCS_ChobiCommand_HideNoise") {
    const Handle component = resolve_ui_component(cmd, host, kFnWeakUi);
    if (component == kNull) return false;
    const bool wait = host.call(kFnWaitPred, {Arg::command()}).as_bool();
    const float duration = wait ? 0.0f : cmd.f32(0x98);
    host.call(kFnNoiseHide, {Arg::handle(component), Arg::f32(duration)});
    return false;
  }
  if (name == "BCS_ChobiCommand_HideGlowImages") {
    const Handle component = resolve_ui_component(cmd, host, kFnWeakUi);
    if (component == kNull) return false;
    const bool wait = host.call(kFnWaitPred, {Arg::command()}).as_bool();
    const float duration = wait ? 0.0f : cmd.f32(0x98);
    host.call(kFnGlowHide, {Arg::handle(component), Arg::f32(duration)});
    return false;
  }
  if (name == "BCS_ChobiCommand_HideScreenImage") {
    const Handle component = resolve_ui_component(cmd, host, kFnWeakScreen);
    if (component == kNull) return false;
    const bool wait = host.call(kFnWaitPred, {Arg::command()}).as_bool();
    const float duration = wait ? 0.0f : cmd.f32(0x98);
    host.call(kFnScreenHide, {Arg::handle(component), Arg::f32(duration)});
    return false;
  }
  if (name == "BCS_ChobiCommand_HideWhiteOut") {
    const Handle component = resolve_ui_component(cmd, host, kFnWeakUi);
    if (component == kNull) return false;
    const bool wait = host.call(kFnWaitPred, {Arg::command()}).as_bool();
    const float duration = wait ? 0.0f : cmd.f32(0x98);
    host.call(kFnFadeHide, {Arg::handle(component), Arg::f32(duration)});
    return false;
  }
  if (name == "BCS_ChobiCommand_ShowGlowImage") {
    const Handle type = host.call(kFnTypeUi, {Arg::u32(0)}).as_handle();
    const Handle inst =
        host.call(kFnInstanced,
                  {Arg::cmd_ptr(0x98), Arg::command(), Arg::handle(type)})
            .as_handle();
    if (inst == kNull) return false;
    const Handle type2 = host.call(kFnTypeUi, {Arg::u32(0)}).as_handle();
    const Handle inst_inner = host.load_u64(inst, 0x10);
    if (!host.weak_object_matches(inst_inner, type2)) return false;
    if (!(cmd.f32(0xb8) > 0.0f)) return false;  // comiss 0,Height; jae
    const Handle world =
        host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
    if (world == kNull) return false;
    Handle weak = host.call(kFnWeakUi, {Arg::u32(0)}).as_handle();
    if (weak != kNull) {
      const Handle weak2 = host.call(kFnWeakUi, {Arg::u32(0)}).as_handle();
      if (weak2 == kNull || !host.weak_object_matches(weak, weak2)) {
        weak = kNull;
      }
    }
    const Handle component =
        host.call(kFnUiComponent,
                  {Arg::field_ptr(world, 0x9e8), Arg::handle(weak)})
            .as_handle();
    if (component == kNull) return false;
    const bool wait = host.call(kFnWaitPred, {Arg::command()}).as_bool();
    const float fade = wait ? 0.0f : cmd.f32(0xd4);
    host.call(kFnGlowShow,
              {Arg::handle(component), Arg::handle(inst),
               cmd_bytes(cmd, 0xa8, 16), Arg::f32(cmd.f32(0xb8)),
               Arg::f32(cmd.f32(0xbc)), cmd_bytes(cmd, 0xc0, 16),
               Arg::f32(cmd.f32(0xd0)), Arg::f32(fade)});
    return false;
  }
  if (name == "BCS_ChobiCommand_ShowScreenImage") {
    if (!(cmd.f32(0xb8) > 0.0f)) return false;
    const Handle type = host.call(kFnTypeUi, {Arg::u32(0)}).as_handle();
    const Handle inst =
        host.call(kFnInstanced,
                  {Arg::cmd_ptr(0x98), Arg::command(), Arg::handle(type)})
            .as_handle();
    if (inst == kNull) return false;
    const Handle type2 = host.call(kFnTypeUi, {Arg::u32(0)}).as_handle();
    const Handle inst_inner = host.load_u64(inst, 0x10);
    if (!host.weak_object_matches(inst_inner, type2)) return false;
    const Handle world =
        host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
    if (world == kNull) return false;
    Handle weak = host.call(kFnWeakScreen, {Arg::u32(0)}).as_handle();
    if (weak != kNull) {
      const Handle weak2 = host.call(kFnWeakScreen, {Arg::u32(0)}).as_handle();
      if (weak2 == kNull || !host.weak_object_matches(weak, weak2)) {
        weak = kNull;
      }
    }
    const Handle component =
        host.call(kFnUiComponent,
                  {Arg::field_ptr(world, 0x9e8), Arg::handle(weak)})
            .as_handle();
    if (component == kNull) return false;
    const bool wait = host.call(kFnWaitPred, {Arg::command()}).as_bool();
    const float fade = wait ? 0.0f : cmd.f32(0xc0);
    host.call(kFnScreenShow,
              {Arg::handle(component), Arg::handle(inst),
               cmd_bytes(cmd, 0xa8, 16), Arg::f32(cmd.f32(0xb8)),
               Arg::f32(cmd.f32(0xbc)), Arg::f32(fade)});
    return false;
  }
  if (name == "BCS_ChobiCommand_HideFrame") {
    const Handle obj =
        resolve_named(host, 0x1d0, kStrHideFrame, "HideFrame", 0x48, 0x20, 0x88,
                      0x60, 0x38);
    if (obj == kNull) return false;
    if (!alive_weak(host, obj, kFnWeakA)) return false;
    const Handle world =
        host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
    const Handle found =
        host.call(kFnLookupFast,
                  {Arg::handle(world), Arg::local_ptr(0x90),
                   Arg::string_literal(kStrHideFrame, "HideFrame")})
            .as_handle();
    if (found != kNull) {
      if (host.call(kFnLookupHasName,
                    {Arg::handle(found),
                     Arg::string_literal(kStrChobiPlayOut, "ChobiPlayOut")})
              .as_bool()) {
        host.call(kFnFramePlayOut, {Arg::handle(found)});
      } else {
        host.virtual_call(found, 0x2c0, {});
      }
    }
    return false;
  }
  if (name == "BCS_ChobiCommand_ShowOverkillBonus") {
    const Handle resolved =
        resolve_named(host, 0x180, kStrShowOverkill, "ShowOverkillBonus", 0x48,
                      0x20, 0x98, 0x60, 0x38);
    if (resolved == kNull) return false;
    if (!alive_weak(host, resolved, kFnWeakA)) return false;
    const Handle obj = host.stack_load_u64(0x98);
    if (obj == kNull) return false;
    const Handle world =
        host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
    const Handle fast =
        host.call(kFnLookupFast,
                  {Arg::handle(world), Arg::local_ptr(0xa0),
                   Arg::string_literal(kStrShowOverkill, "ShowOverkillBonus")})
            .as_handle();
    if (fast != kNull) {
      const Handle weak = host.call(kFnWeakOverkill, {Arg::u32(0)}).as_handle();
      const Handle inner = host.load_u64(fast, 0x10);
      if (host.weak_object_matches(inner, weak)) {
        if (host.load_u8(fast, 0x4a1) != 0) {
          host.call(kFnOverkillReset, {Arg::handle(fast)});
        }
        host.call(kFnOverkillApply,
                  {Arg::handle(fast), Arg::cmd_ptr(0x98)});
        return false;
      }
    }
    const Handle world2 =
        host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
    const Handle fallback =
        host.call(kFnLookupFallback,
                  {Arg::handle(world2), Arg::local_ptr(0xa8),
                   Arg::string_literal(kStrShowOverkill, "ShowOverkillBonus")})
            .as_handle();
    if (fallback == kNull) return false;
    const Handle weak2 =
        host.call(kFnWeakOverkill, {Arg::u32(0)}).as_handle();
    const Handle inner = host.load_u64(fallback, 0x10);
    if (!host.weak_object_matches(inner, weak2)) {
      return false;
    }
    if (!host.call(kFnLookupAlive,
                   {Arg::handle(fallback),
                    Arg::string_literal(kStrShowOverkill, "ShowOverkillBonus")})
             .as_bool()) {
      return false;
    }
    host.call(kFnOverkillReset, {Arg::handle(fallback)});
    host.call(kFnOverkillApply,
              {Arg::handle(fallback), Arg::cmd_ptr(0x98)});
    return false;
  }
  if (name == "BCS_ChobiCommand_HideOverkillBonus") {
    const Handle weak0 = host.call(kFnWeakOverkill, {Arg::u32(0)}).as_handle();
    const Handle world =
        host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
    const Handle obj =
        host.call(kFnLookupFast,
                  {Arg::handle(world), Arg::local_ptr(0x30),
                   Arg::string_literal(kStrHideOverkill, "HideOverkillBonus")})
            .as_handle();
    (void)weak0;
    if (obj == kNull) return false;
    const Handle weak2 = host.call(kFnWeakOverkill, {Arg::u32(0)}).as_handle();
    const Handle inner = host.load_u64(obj, 0x10);
    if (host.weak_object_matches(inner, weak2)) {
      host.call(kFnOverkillHide, {Arg::handle(obj)});
    }
    return false;
  }
  if (name == "BCS_ChobiCommand_ShowBlackBelt") {
    const Handle obj =
        resolve_named(host, 0x158, kStrShowBlackBelt, "ShowBlackBelt", 0x48,
                      0x20, 0x88, 0x60, 0x38);
    if (obj == kNull) return false;
    if (!alive_weak(host, obj, kFnWeakA)) return false;
    const Handle world =
        host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
    const Handle target =
        host.call(kFnLookupFallback,
                  {Arg::handle(world), Arg::local_ptr(0x90),
                   Arg::string_literal(kStrShowBlackBelt, "ShowBlackBelt")})
            .as_handle();
    if (target == kNull) return false;
    if (!host
             .call(kFnLookupSetText,
                   {Arg::handle(target),
                    Arg::string_literal(kStrShowBlackBelt, "ShowBlackBelt"),
                    Arg::string_literal(kStrBlackBeltWidget,
                                        "WB_MessageBlackBelt"),
                    Arg::string_literal(kStrChobiSetText, "ChobiSetText")})
             .as_bool()) {
      return false;
    }
    host.call(kFnTextSet, {Arg::handle(target), Arg::cmd_ptr(0x98)});
    host.call(kFnLookupAlive,
              {Arg::handle(target),
               Arg::string_literal(kStrShowBlackBelt, "ShowBlackBelt")});
    return false;
  }
  if (name == "BCS_ChobiCommand_ShowMainGameHud") {
    const Handle widget = cmd.u64(0xa0);
    if (widget == kNull) return false;
    const Handle weak1 = host.call(kFnWeakA, {Arg::u32(0)}).as_handle();
    const Handle created0 =
        host.virtual_call(widget, 0x8, {Arg::handle(weak1)}).as_handle();
    if (created0 == kNull) return false;
    if (!alive_weak(host, created0, kFnWeakA)) return false;
    const Handle world =
        host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
    if (world == kNull) return false;
    host.call(kFnHudEnumerate,
              {Arg::handle(world), Arg::local_ptr(0x20), Arg::local_ptr(0x40),
               Arg::u8(1)});
    const Handle out_ptr = host.stack_load_u64(0x20);
    const uint32_t out_count = host.stack_load_u32(0x28);
    bool aborted = false;
    for (uint32_t i = 0; i < out_count; ++i) {
      const Handle entry = host.array_load_u64(out_ptr, i);
      if (entry == kNull) continue;
      const uint32_t name_index = host.load_u32(entry, 0xc);
      if ((host.fname_flags(name_index) & 0x10200000u) == 0) {
        aborted = true;
        break;
      }
    }
    if (aborted) {
      if (out_ptr != kNull) host.call(kFnFree, {Arg::handle(out_ptr)});
      return false;
    }
    Handle init_owner = kNull;
    if (cmd.u64(0xac) != 0) {
      const Handle weak3 = host.call(kFnWeakA, {Arg::u32(0)}).as_handle();
      if (weak3 != kNull && host.weak_object_matches(created0, weak3)) {
        init_owner = created0;
      }
      const Handle init =
          host.call(kFnHudInit,
                    {Arg::handle(init_owner), Arg::u64(cmd.u64(0xac)),
                     Arg::u32(1)})
              .as_handle();
      if (init == kNull) {
        if (out_ptr != kNull) host.call(kFnFree, {Arg::handle(out_ptr)});
        return false;
      }
      if (host.load_u8(init, 0xb4) != 0) {
        if (out_ptr != kNull) host.call(kFnFree, {Arg::handle(out_ptr)});
        return false;
      }
      init_owner = init;
    }
    const Handle hud =
        host.call(kFnLookupFallback,
                  {Arg::handle(world), Arg::local_ptr(0x40),
                   Arg::string_literal(kStrShowMainGameHud, "ShowMainGameHud")})
            .as_handle();
    if (hud == kNull) {
      if (out_ptr != kNull) host.call(kFnFree, {Arg::handle(out_ptr)});
      return false;
    }
    if (init_owner != kNull) {
      host.virtual_call(hud, 0x250,
                        {Arg::handle(init_owner), Arg::u32(0)});
    }
    host.call(kFnHudZOrder, {Arg::handle(hud), Arg::u32(cmd.u32(0xa8))});
    if (out_ptr != kNull) host.call(kFnFree, {Arg::handle(out_ptr)});
    return false;
  }
  if (name == "BCS_ChobiCommand_WhiteOut") {
    const Handle world =
        host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
    if (world == kNull) return false;
    const Handle component =
        host.call(kFnWhiteOutComp, {Arg::handle(world)}).as_handle();
    if (component == kNull) return false;
    const bool wait = host.call(kFnWaitPred, {Arg::command()}).as_bool();
    const float duration = wait ? 0.0f : cmd.f32(0x98);
    const uint32_t color = cmd.u32(0x9c);
    if (cmd.u8(0xa0) != 0 && duration > 0.0f) {
      host.call(kFnArmTimer, {Arg::command()});
      const Handle del =
          host.call(kFnDelegateAlloc, {Arg::u32(0x28), Arg::local_ptr(0x20)})
              .as_handle();
      if (del != kNull) {
        const Handle ctx =
            host.call(kFnDelegateCtx, {}).as_handle();
        host.store_u64(del, 0x10, ctx);
        host.store_u64(del, 0x18, 0);
        host.call(kFnDelegateBind,
                  {Arg::field_ptr(del, 0x18), Arg::local_ptr(0x60)});
        host.store_u64(del, 0x20, kFnWhiteOutCont);
      }
      const bool busy =
          host.call(kFnWhiteOutRun,
                    {Arg::handle(component), Arg::f32(duration),
                     Arg::u32(color), Arg::local_ptr(0x20)})
              .as_bool();
      if (busy) return true;
      host.call(kFnWhiteOutCont, {Arg::command()});
      return false;
    }
    host.call(kFnWhiteOutRun,
              {Arg::handle(component), Arg::f32(duration),
               Arg::u32(color), Arg::local_ptr(0x20)});
    return false;
  }
  if (name == "BCS_ChobiCommand_ShowSubLevel") {
    host.call(kFnSubPrep, {Arg::command()});
    const Handle obj =
        host.call(kFnSubObj,
                  {Arg::command(),
                   Arg::string_literal(kStrShowSubLevel, "ShowSubLevel")})
            .as_handle();
    if (obj == kNull) return false;
    host.virtual_call(obj, 0x2c0, {Arg::u8(1)});
    host.call(kFnSubWaitFlag, {Arg::handle(obj), Arg::u8(1)});
    if (cmd.u8(0xa8) == 0) return false;
    const uint32_t state =
        host.call(kFnSubState, {Arg::handle(obj)}).as_u32() & 0xFFu;
    if (state == 6) return false;
    const bool waiting =
        host.virtual_call_on_command(cmd, 0x2e8,
                                     {Arg::u8(static_cast<uint8_t>(state)),
                                      Arg::local_ptr(0x38)})
            .as_bool();
    if (waiting) return false;
    host.call(kFnSubRegister, {Arg::command(), Arg::handle(obj)});
    return true;
  }
  if (name == "BCS_ChobiCommand_HideSubLevel") {
    host.call(kFnSubPrep, {Arg::command()});
    const Handle obj =
        host.call(kFnSubObj,
                  {Arg::command(),
                   Arg::string_literal(kStrHideSubLevel, "HideSubLevel")})
            .as_handle();
    if (obj == kNull) return false;
    host.call(kFnSubWaitFlag, {Arg::handle(obj), Arg::u8(0)});
    host.virtual_call(obj, 0x2c0, {Arg::u8(0)});
    if (host.virtual_call(obj, 0x2e0, {}).as_bool()) return false;
    host.virtual_call(obj, 0x2d8, {});
    if (cmd.u8(0xa8) != 0) {
      const uint32_t state =
          host.call(kFnSubState, {Arg::handle(obj)}).as_u32() & 0xFFu;
      if (((state - 5u) & 0xFFu) <= 2u) {
        host.call(kFnSubRegister, {Arg::command(), Arg::handle(obj)});
        return true;
      }
    }
    return false;
  }
  if (name == "BCS_ChobiCommand_SpawnEffect") {
    const Handle type = host.call(kFnTypeEffect, {Arg::u32(0)}).as_handle();
    const Handle inst =
        host.call(kFnInstanced,
                  {Arg::cmd_ptr(0x98), Arg::command(), Arg::handle(type)})
            .as_handle();
    if (inst == kNull) return false;
    const Handle type2 = host.call(kFnTypeEffect, {Arg::u32(0)}).as_handle();
    const Handle inst_inner = host.load_u64(inst, 0x10);
    if (!host.weak_object_matches(inst_inner, type2)) return false;
    static const double kOnes[3] = {1.0, 1.0, 1.0};
    const uint8_t* ones = reinterpret_cast<const uint8_t*>(kOnes);
    const Handle spawned =
        host.call(kFnSpawnRun,
                  {Arg::command(), Arg::handle(inst), cmd_bytes(cmd, 0xa8, 24),
                   cmd_bytes(cmd, 0xc0, 24), Arg::bytes(ones, 24), Arg::u8(1),
                   Arg::u8(1), Arg::u8(0), Arg::u8(1)})
            .as_handle();
    if (spawned != kNull && cmd.u64(0xd8) != 0) {
      host.call(kFnSpawnName,
                {Arg::field_ptr(spawned, 0x68), Arg::cmd_ptr(0xd8)});
    }
    return false;
  }
  if (name == "BCS_ChobiCommand_StopEffect" ||
      name == "BCS_ChobiCommand_StopEffectImmediate") {
    if (cmd.u64(0x98) == 0) return false;
    const Handle world =
        host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
    if (world == kNull) return false;
    const uint32_t id = host.call(kFnStopId, {}).as_u32();
    const uint32_t flags = id | 0x90020000u;
    const Handle ctx = host.call(kFnStopCtx, {Arg::u32(0)}).as_handle();
    host.call(kFnStopQuery,
              {Arg::handle(ctx), Arg::local_ptr(0x30), Arg::u8(1),
               Arg::u32(0x10), Arg::u32(flags)});
    uint32_t index = host.stack_load_u32(0x40);
    int32_t count = static_cast<int32_t>(host.stack_load_u32(0x38));
    Handle array = host.stack_load_u64(0x30);
    bool first_pass = true;
    bool at_entry = false;
    for (;;) {
      if (first_pass) {
        first_pass = false;
        index = (index + 1u) & 0xFFFFFFFFu;
        host.stack_store_u32(0x40, index);
        if (static_cast<int32_t>(index) < count) {
          for (;;) {
            if (host.array_load_u64(array, index) != kNull) {
              at_entry = true;
              break;
            }
            index = (index + 1u) & 0xFFFFFFFFu;
            host.stack_store_u32(0x40, index);
            if (static_cast<int32_t>(index) >= count) break;
          }
        }
      } else {
        index = host.stack_load_u32(0x40);
        count = static_cast<int32_t>(host.stack_load_u32(0x38));
        array = host.stack_load_u64(0x30);
        for (;;) {
          index = (index + 1u) & 0xFFFFFFFFu;
          host.stack_store_u32(0x40, index);
          if (static_cast<int32_t>(index) >= count) {
            at_entry = false;
            break;
          }
          if (host.array_load_u64(array, index) != kNull) {
            at_entry = true;
            break;
          }
        }
      }
      const int32_t signed_index = static_cast<int32_t>(index);
      if (signed_index < 0 || signed_index >= count) break;
      const Handle entry = host.array_load_u64(array, index);
      if (entry != kNull && at_entry) {
        const uint32_t name_index = host.load_u32(entry, 0xc);
        if ((host.fname_flags(name_index) & 0x10200000u) == 0) {
          Handle owner = host.load_u64(entry, 0xb0);
          if (owner == kNull) {
            owner = host.call(kFnStopOwner, {Arg::handle(entry)}).as_handle();
          }
          if (owner == world) {
            const Handle names = host.load_u64(entry, 0x68);
            const int32_t name_count =
                static_cast<int32_t>(host.load_u32(entry, 0x70));
            const Handle r9 = host.load_u64(entry, 0xa8);
            bool matched = false;
            for (int32_t j = 0; j < name_count; ++j) {
              if (host.array_load_u64(names, static_cast<uint32_t>(j)) ==
                  cmd.u64(0x98)) {
                matched = true;
                break;
              }
            }
            if (matched ||
                (r9 != kNull &&
                 host.call(kFnStopNameMatch,
                           {Arg::handle(r9), Arg::u64(cmd.u64(0x98))})
                     .as_bool())) {
              if (cmd.u8(0xa0) != 0) {
                host.virtual_call(entry, 0xad0, {});
              } else {
                host.virtual_call(entry, 0x2b0, {});
              }
            }
          }
        }
      }
    }
    if (array != kNull) host.call(kFnFree, {Arg::handle(array)});
    return false;
  }
  return false;
}

const std::vector<HandlerInfo>& table() {
  static const std::vector<HandlerInfo> kHandlers = {
      {"BCS_ChobiCommand_HideFrame", "HideFrame", "registry_hide_frame",
       0x144d7f270ULL, 390, 0x144d7f240ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_HideGlowImages", "HideGlowImages",
       "ui_component_fade_hide_0x144d5c910", 0x144d7f500ULL, 213,
       0x144d7f4d0ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_HideInputGuide", "HideInputGuide",
       "registry_input_guide_hide", 0x144d7f610ULL, 482, 0x144d7f5e0ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_HideNoise", "HideNoise",
       "ui_component_fade_hide_0x144d5c920", 0x144d7f830ULL, 213,
       0x144d7f800ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_HideOverkillBonus", "HideOverkillBonus",
       "registry_overkill_hide", 0x144d8a200ULL, 136, 0x144d8a1a0ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_HideScreenImage", "HideScreenImage",
       "ui_component_fade_hide_0x144d5dd20", 0x144d7f940ULL, 213,
       0x144d7f910ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_HideSubLevel", "HideSubLevel", "sublevel_hide",
       0x144d6f6b0ULL, 160, 0x144d6f680ULL,
       ReturnContract::ConditionalYield},
      {"BCS_ChobiCommand_HideWhiteOut", "HideWhiteOut",
       "ui_component_fade_hide_0x144d5c930", 0x144d7fb60ULL, 213,
       0x144d7fb30ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ShowBlackBelt", "ShowBlackBelt",
       "registry_black_belt_set_text", 0x144d84450ULL, 423, 0x144d84420ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ShowGlowImage", "ShowGlowImage",
       "instanced_show_glow_image", 0x144d86c60ULL, 451, 0x144d86bd0ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ShowInputGuide", "ShowInputGuide",
       "registry_input_guide_show", 0x144d87750ULL, 561, 0x144d87710ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ShowMainGameHud", "ShowMainGameHud",
       "instanced_widget_main_game_hud", 0x144d89e00ULL, 591, 0x144d89dc0ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ShowNoise", "ShowNoise", "ui_component_noise_show",
       0x144d8a090ULL, 271, 0x144d8a050ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ShowOverkillBonus", "ShowOverkillBonus",
       "registry_overkill_show", 0x144d8a290ULL, 566, 0x144d8a1d0ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ShowScreenImage", "ShowScreenImage",
       "instanced_show_screen_image", 0x144d8a530ULL, 395, 0x144d8a4d0ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ShowSubLevel", "ShowSubLevel", "sublevel_show",
       0x144d6f8a0ULL, 160, 0x144d6f870ULL,
       ReturnContract::ConditionalYield},
      {"BCS_ChobiCommand_SpawnEffect", "SpawnEffect", "spawn_effect",
       0x144d69000ULL, 304, 0x144d68f80ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_StopEffect", "StopEffect", "stop_effect",
       0x144d69160ULL, 485, 0x144d69130ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_StopEffectImmediate", "StopEffectImmediate",
       "stop_effect_immediate", 0x144d69160ULL, 485, 0x144d69350ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_WhiteOut", "WhiteOut", "fade_whiteout",
       0x144d8ef70ULL, 386, 0x144d8eed0ULL,
       ReturnContract::ConditionalYield},
  };
  return kHandlers;
}

}  // namespace

uint8_t CommandBytes::u8(std::size_t offset) const {
  return offset < kSize ? bytes[offset] : uint8_t{0};
}

uint32_t CommandBytes::u32(std::size_t offset) const {
  if (offset + 4 > kSize) return 0;
  return static_cast<uint32_t>(bytes[offset]) |
         (static_cast<uint32_t>(bytes[offset + 1]) << 8) |
         (static_cast<uint32_t>(bytes[offset + 2]) << 16) |
         (static_cast<uint32_t>(bytes[offset + 3]) << 24);
}

int32_t CommandBytes::i32(std::size_t offset) const {
  return static_cast<int32_t>(u32(offset));
}

uint64_t CommandBytes::u64(std::size_t offset) const {
  if (offset + 8 > kSize) return 0;
  return static_cast<uint64_t>(u32(offset)) |
         (static_cast<uint64_t>(u32(offset + 4)) << 32);
}

float CommandBytes::f32(std::size_t offset) const {
  return f32_from_bits(u32(offset));
}

void CommandBytes::set_u8(std::size_t offset, uint8_t value) {
  if (offset < kSize) bytes[offset] = value;
}

void CommandBytes::set_u32(std::size_t offset, uint32_t value) {
  if (offset + 4 > kSize) return;
  for (int i = 0; i < 4; ++i) {
    bytes[offset + static_cast<std::size_t>(i)] =
        static_cast<uint8_t>((value >> (8 * i)) & 0xFFu);
  }
}

void CommandBytes::set_i32(std::size_t offset, int32_t value) {
  set_u32(offset, static_cast<uint32_t>(value));
}

void CommandBytes::set_u64(std::size_t offset, uint64_t value) {
  if (offset + 8 > kSize) return;
  set_u32(offset, static_cast<uint32_t>(value));
  set_u32(offset + 4, static_cast<uint32_t>(value >> 32));
}

void CommandBytes::set_f32(std::size_t offset, float value) {
  set_u32(offset, f32_to_bits(value));
}

void CommandBytes::write_zero(std::size_t offset, std::size_t count) {
  for (std::size_t i = 0; i < count && offset + i < kSize; ++i) {
    bytes[offset + i] = 0;
  }
}

Arg Arg::handle(Handle value) { Arg a; a.kind = ArgKind::Handle; a.u = value; return a; }
Arg Arg::command() { Arg a; a.kind = ArgKind::Command; return a; }
Arg Arg::cmd_ptr(uint32_t offset) { Arg a; a.kind = ArgKind::CmdPtr; a.aux = offset; return a; }
Arg Arg::local_ptr(uint32_t offset) { Arg a; a.kind = ArgKind::LocalPtr; a.aux = offset; return a; }
Arg Arg::u8(uint8_t value) { Arg a; a.kind = ArgKind::U8; a.u = value; return a; }
Arg Arg::u32(uint32_t value) { Arg a; a.kind = ArgKind::U32; a.u = value; return a; }
Arg Arg::i32(int32_t value) { Arg a; a.kind = ArgKind::I32; a.u = static_cast<uint32_t>(value); return a; }
Arg Arg::u64(uint64_t value) { Arg a; a.kind = ArgKind::U64; a.u = value; return a; }
Arg Arg::f32(float value) { Arg a; a.kind = ArgKind::F32; a.u = f32_to_bits(value); return a; }
Arg Arg::fname(uint64_t value) { Arg a; a.kind = ArgKind::FName; a.u = value; return a; }
Arg Arg::string_literal(uint64_t va, std::string_view value) {
  Arg a;
  a.kind = ArgKind::StringLiteral;
  a.u = va;
  a.text = std::string(value);
  return a;
}
Arg Arg::field_ptr(Handle object, uint32_t offset) {
  Arg a;
  a.kind = ArgKind::FieldPtr;
  a.u = object;
  a.aux = offset;
  return a;
}
Arg Arg::bytes(const uint8_t* data, uint32_t size) {
  Arg a;
  a.kind = ArgKind::Bytes;
  a.size = size > 24 ? 24 : size;
  a.aux = a.size;
  for (uint32_t i = 0; i < a.size; ++i) a.data[i] = data[i];
  return a;
}

const std::vector<HandlerInfo>& handlers() { return table(); }

const HandlerInfo* find_handler(std::string_view class_name) {
  for (const HandlerInfo& info : handlers()) {
    if (class_name == info.class_name) return &info;
  }
  return nullptr;
}

bool initialize_command(std::string_view class_name, CommandBytes& cmd) {
  if (find_handler(class_name) == nullptr) return false;
  cmd.bytes.fill(0);
  if (class_name == "BCS_ChobiCommand_ShowInputGuide") {
    cmd.set_u8(0x98, 4);
    cmd.write_zero(0xa0, 16);
    cmd.set_u8(0xb0, 0);
    return true;
  }
  if (class_name == "BCS_ChobiCommand_ShowNoise") {
    cmd.set_u32(0x98, 0x3dcccccd);
    cmd.set_u32(0x9c, 0x3f800000);
    cmd.set_u32(0xa0, 0x41c00000);
    return true;
  }
  if (class_name == "BCS_ChobiCommand_HideNoise") {
    cmd.set_u32(0x98, 0x3dcccccd);  // 0.1f (p09 top says 0.2)
    return true;
  }
  if (class_name == "BCS_ChobiCommand_HideGlowImages") {
    cmd.set_u32(0x98, 0x3e99999a);  // 0.3f
    return true;
  }
  if (class_name == "BCS_ChobiCommand_HideScreenImage") {
    cmd.set_u32(0x98, 0x3e4ccccd);  // 0.2f
    return true;
  }
  if (class_name == "BCS_ChobiCommand_HideWhiteOut") {
    cmd.set_u32(0x98, 0x3f000000);  // 0.5f
    return true;
  }
  if (class_name == "BCS_ChobiCommand_ShowGlowImage") {
    cmd.write_zero(0x98, 16);
    cmd.set_u64(0xa8, 0x4049000000000000ULL);  // Position.X = 50.0
    cmd.set_u64(0xb0, 0x4049000000000000ULL);  // Position.Y = 50.0
    cmd.set_u32(0xb8, 0x42480000);             // Height = 50.0f
    cmd.set_u32(0xbc, 0);                      // Angle = 0.0f
    cmd.set_u32(0xc0, 0x3f800000);             // R = 1.0
    cmd.set_u32(0xc4, 0x3f59999a);             // G = 0.85
    cmd.set_u32(0xc8, 0x3f000000);             // B = 0.5
    cmd.set_u32(0xcc, 0x3f800000);             // A = 1.0
    cmd.set_u32(0xd0, 0x3f99999a);             // PulseSeconds = 1.2
    cmd.set_u32(0xd4, 0x3f000000);             // FadeSeconds = 0.5
    return true;
  }
  if (class_name == "BCS_ChobiCommand_ShowScreenImage") {
    cmd.write_zero(0x98, 16);
    cmd.set_u64(0xa8, 0x4049000000000000ULL);
    cmd.set_u64(0xb0, 0x4049000000000000ULL);
    cmd.set_u32(0xb8, 0x42480000);
    cmd.set_u32(0xbc, 0);
    cmd.set_u32(0xc0, 0x3e99999a);  // FadeSeconds = 0.3
    return true;
  }
  if (class_name == "BCS_ChobiCommand_ShowOverkillBonus" ||
      class_name == "BCS_ChobiCommand_ShowBlackBelt") {
    cmd.write_zero(0x98, 16);
    return true;
  }
  if (class_name == "BCS_ChobiCommand_ShowMainGameHud") {
    cmd.write_zero(0x98, 16);
    cmd.set_u64(0xa8, 0);
    cmd.set_u32(0xb0, 0);
    return true;
  }
  if (class_name == "BCS_ChobiCommand_WhiteOut") {
    cmd.set_u32(0x98, 0x3f800000);  // Duration = 1.0f
    cmd.set_u32(0x9c, 0xffffffff);  // Color = global 0x146945600
    cmd.set_u8(0xa0, 1);            // Wait = true
    return true;
  }
  if (class_name == "BCS_ChobiCommand_ShowSubLevel" ||
      class_name == "BCS_ChobiCommand_HideSubLevel") {
    cmd.write_zero(0x98, 0x30);
    cmd.set_u8(0xa8, 1);            // Wait = true (base ctor)
    cmd.set_u32(0xac, 0x41a00000);  // MaxWaitSeconds = 20.0f
    cmd.set_u32(0xb0, 0);
    return true;
  }
  if (class_name == "BCS_ChobiCommand_SpawnEffect") {
    cmd.write_zero(0x98, 0x48);
    return true;
  }
  if (class_name == "BCS_ChobiCommand_StopEffect") {
    cmd.set_u64(0x98, 0);
    cmd.set_u8(0xa0, 0);
    return true;
  }
  if (class_name == "BCS_ChobiCommand_StopEffectImmediate") {
    cmd.set_u64(0x98, 0);
    cmd.set_u8(0xa0, 1);
    return true;
  }
  if (class_name == "BCS_ChobiCommand_HideInputGuide" ||
      class_name == "BCS_ChobiCommand_HideFrame" ||
      class_name == "BCS_ChobiCommand_HideOverkillBonus") {
    return true;
  }
  return false;
}

ExecResult execute_handler(std::string_view class_name,
                           const CommandBytes& cmd, Host& host) {
  const HandlerInfo* info = find_handler(class_name);
  if (info == nullptr) return {false, false, false};
  const bool result = execute_impl(class_name, cmd, host);
  return {true, true, result};
}

}  // namespace recovered_bcs_presentation
}  // namespace story
}  // namespace dg
