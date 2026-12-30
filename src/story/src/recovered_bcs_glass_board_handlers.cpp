#include "dg/story/recovered_bcs_glass_board_handlers.hpp"

#include <cstring>
#include <utility>

namespace dg {
namespace story {
namespace recovered_bcs_glass_board {

namespace {

// Shipping-exe function VAs used by the modeled Execute bodies.
constexpr uint64_t kFnRoot = 0x144d56740;            // root/context resolver
constexpr uint64_t kFnSave = 0x144d56d30;            // root+0x1f8 weak resolve
constexpr uint64_t kFnUiFromRoot1e0 = 0x144d56ca0;   // root+0x1e0 weak resolve
constexpr uint64_t kFnUiFromRoot1e8 = 0x144d56dc0;   // root+0x1e8 weak resolve
constexpr uint64_t kFnPlacedBy1 = 0x144d56cb0;       // AddGlass PlacedBy==1 gate
constexpr uint64_t kFnPlacedBy2 = 0x144d56c10;       // AddGlass PlacedBy==2 gate
constexpr uint64_t kFnFindGlass = 0x144e09f50;       // Save.FindGlass(DrinkID)
constexpr uint64_t kFnAddGlassEffect = 0x144deb190;  // (ui, glass, placedBy)
constexpr uint64_t kFnArrangeBoard = 0x144dc5aa0;    // (board, spacing)
constexpr uint64_t kFnRemoveGlass = 0x144dc6a40;     // (board, glass)
constexpr uint64_t kFnSetGlassLabel = 0x144dc4c20;   // (glass, &FText)
constexpr uint64_t kFnInstanceOf = 0x144c31740;      // (0) -> singleton owner
constexpr uint64_t kFnMakeEffect = 0x144484390;      // (&struct, cmd, owner)
constexpr uint64_t kFnArrayReserve = 0x14115d520;    // snapshot alloc helper
constexpr uint64_t kFnArrayCopy = 0x144af5a90;       // (dst, src, count)
constexpr uint64_t kFnArrayFree = 0x1411c4430;       // (buf)
constexpr uint64_t kFnAlloc40 = 0x144d37810;         // (0x40)
constexpr uint64_t kFnFree40 = 0x144d37880;          // (ptr, 0x40)
constexpr uint64_t kFnQuatTransform = 0x14125cb50;   // (&out, &src)
constexpr uint64_t kFnCombineTransform = 0x14125b5d0;  // (&dst, &src)
constexpr uint64_t kFnInitSpawnParams = 0x142f9dd30;  // (&params)
constexpr uint64_t kFnSpawnContext = 0x144c332d0;    // (0)
constexpr uint64_t kFnSpawnActor = 0x142a07040;      // (world, ctx, &xform, &params)
constexpr uint64_t kFnActorSetup1 = 0x144c4a4a0;     // (actor, 0)
constexpr uint64_t kFnActorSetup2 = 0x144c466e0;     // (actor)
constexpr uint64_t kFnEffectDuration = 0x144c43c60;  // (effect) -> f32
constexpr uint64_t kFnRetain = 0x14141a2a0;          // intrusive retain
constexpr uint64_t kFnMakeFNameAscii = 0x141303e40;  // FName(&tmp, len, char*, 1)
constexpr uint64_t kFnHideBoardEffect = 0x144ccbfa0;  // (comp, speed)
constexpr uint64_t kFnShowBoardEffect = 0x144ccbfe0;  // (comp, speed)
constexpr uint64_t kFnSoundOwner = 0x142e45f70;      // (0) -> singleton
constexpr uint64_t kFnTimerHelper = 0x144d697b0;     // CountUp vtable slot 0x2e8
constexpr uint64_t kFnResolveContext = 0x144d49b10;  // (ctx) -> scene object
constexpr uint64_t kFnWeakAssign = 0x141502df0;      // (&weak, &local)
constexpr uint64_t kFnGetTarget = 0x142884850;       // (cmd, 0) -> actor
constexpr uint64_t kFnRootFlag = 0x144d56750;        // weak root+0x30 +0x135
constexpr uint64_t kFnApplyAlcoholMax = 0x144daafa0;  // (target, max)
constexpr uint64_t kFnArmTimer = 0x144d563d0;        // arm wait timer from cmd
constexpr uint64_t kFnCountUpTick = 0x144d69830;     // start CountUp tick
constexpr uint64_t kFnPreviewRange = 0x144e17910;    // (ui, &min, &max)
constexpr uint64_t kFnPreviewCancel = 0x144e204d0;   // (ui, max)
constexpr uint64_t kFnPreviewTick = 0x144d71960;     // start Preview tick

float f32_from_bits(uint32_t bits) {
  float value = 0.0f;
  static_assert(sizeof(value) == sizeof(bits), "IEEE-754 float32 expected");
  std::memcpy(&value, &bits, sizeof(value));
  return value;
}

uint32_t f32_to_bits(float value) {
  uint32_t bits = 0;
  std::memcpy(&bits, &value, sizeof(bits));
  return bits;
}

double f64_from_bits(uint64_t bits) {
  double value = 0.0;
  static_assert(sizeof(value) == sizeof(bits), "IEEE-754 float64 expected");
  std::memcpy(&value, &bits, sizeof(value));
  return value;
}

uint64_t f64_to_bits(double value) {
  uint64_t bits = 0;
  std::memcpy(&bits, &value, sizeof(bits));
  return bits;
}

const HandlerInfo* find_handler_impl(std::string_view class_name) {
  for (const HandlerInfo& info : handlers()) {
    if (class_name == info.class_name) {
      return &info;
    }
  }
  return nullptr;
}

// Mirrors the inline global-retain gate at 0x1489189c0:
//   gate = byte[0x1489189c0] != 0
//   if (gate && obj != null) call 0x14141a2a0(obj)
void gate_retain(Host& host, Handle object) {
  const bool gate = host.global_retain_gate();
  if (gate && object != kNull) {
    host.call(kFnRetain, {Arg::handle(object)});
  }
}

// Inline InstancedStruct/weak-object resolve shared by CountUpFamAlcoholMax
// (offset 0xa0) and ShowBoardPlayerAlcoholMaxPreview (offset 0xa0):
//   if (cmd+0xa8 != 0 && cmd+0xa0 != 0) {
//     g  = call 0x142e45f70(0)
//     e  = call 0x144484390(cmd+0xa0, cmd, g)
//     if (e) {
//       g2 = call 0x142e45f70(0)
//       t  = [e+0x10]
//       idx = sext32(i32[g2+0x38])
//       if (idx > i32[t+0x38]) e = null
//       else if (i32<t+0x30>[idx] != g2+0x30) e = null
//     }
//   } else e = null
Handle resolve_instanced_effect(const CommandBytes& cmd, Host& host,
                                uint32_t offset) {
  if (cmd.u64(offset + 8) == 0 || cmd.u64(offset) == 0) {
    return kNull;
  }
  const Handle g = host.call(kFnSoundOwner, {Arg::u32(0)}).as_handle();
  Handle effect =
      host.call(kFnMakeEffect, {Arg::cmd_ptr(offset), Arg::command(),
                                Arg::handle(g)})
          .as_handle();
  if (effect == kNull) {
    return kNull;
  }
  const Handle g2 = host.call(kFnSoundOwner, {Arg::u32(0)}).as_handle();
  const Handle owner = host.load_u64(effect, 0x10);
  const int64_t index =
      static_cast<int32_t>(host.load_u32(g2, 0x38));
  const int64_t limit =
      static_cast<int32_t>(host.load_u32(owner, 0x38));
  if (index > limit) {
    return kNull;
  }
  const Handle array = host.load_u64(owner, 0x30);
  const uint64_t entry =
      host.load_u64(array, static_cast<uint32_t>(index) * 8u);
  if (entry != g2 + 0x30) {
    return kNull;
  }
  return effect;
}

// AddGlass.Execute (0x144d6cc20)
void exec_add_glass(CommandBytes& cmd, Host& host) {
  const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
  if (root == kNull) {
    return;
  }
  const Handle save = host.call(kFnSave, {Arg::handle(root)}).as_handle();
  const Handle ui =
      host.call(kFnUiFromRoot1e0, {Arg::handle(root)}).as_handle();
  if (save == kNull || ui == kNull) {
    return;
  }
  const Handle glass =
      host.call(kFnFindGlass,
                {Arg::handle(save), Arg::i32(cmd.i32(0x98))})
          .as_handle();
  if (glass == kNull) {
    return;
  }
  const uint8_t selector = cmd.u8(0x9c);
  Handle placed = kNull;
  if (selector - 1 == 0) {
    placed = host.call(kFnPlacedBy1, {Arg::handle(root)}).as_handle();
  } else if (selector - 1 == 1) {
    placed = host.call(kFnPlacedBy2, {Arg::handle(root)}).as_handle();
  }
  if (selector != 0 && placed == kNull) {
    return;
  }
  host.call(kFnAddGlassEffect,
            {Arg::handle(ui), Arg::handle(glass), Arg::handle(placed)});
}

// ArrangeGlassesSymmetric.Execute (0x144d6cd10)
void exec_arrange_symmetric(CommandBytes& cmd, Host& host) {
  const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
  if (root == kNull) {
    return;
  }
  const Handle ui =
      host.call(kFnUiFromRoot1e0, {Arg::handle(root)}).as_handle();
  if (ui == kNull) {
    return;
  }
  const Handle board = host.load_u64(ui, 0x1e8);
  if (board == kNull) {
    return;
  }
  gate_retain(host, board);
  if (!host.weak_object_valid(board)) {
    return;
  }
  host.call(kFnArrangeBoard,
            {Arg::handle(board), Arg::f32(cmd.f32(0x98))});
}

// BreakAllGlasses.Execute (0x144d6ce20)
void exec_break_all_glasses(CommandBytes& cmd, Host& host) {
  const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
  if (root == kNull) {
    host.virtual_call_on_command(cmd, 0x170, {});
    return;
  }
  const Handle ui =
      host.call(kFnUiFromRoot1e0, {Arg::handle(root)}).as_handle();
  if (ui == kNull) {
    host.virtual_call_on_command(cmd, 0x170, {});
    return;
  }
  const Handle board = host.load_u64(ui, 0x1e8);
  gate_retain(host, board);
  const Handle world =
      host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
  if (board == kNull) {
    return;
  }
  if (!host.weak_object_valid(board)) {
    return;
  }
  if (world == kNull) {
    return;
  }
  const Handle g = host.call(kFnInstanceOf, {Arg::u32(0)}).as_handle();
  const Handle effect =
      host.call(kFnMakeEffect, {Arg::cmd_ptr(0x98), Arg::command(),
                                Arg::handle(g)})
          .as_handle();
  if (effect == kNull) {
    return;
  }
  const Handle g2 = host.call(kFnInstanceOf, {Arg::u32(0)}).as_handle();
  const Handle owner = host.load_u64(effect, 0x10);
  const int64_t index =
      static_cast<int32_t>(host.load_u32(g2, 0x38));
  const int64_t limit =
      static_cast<int32_t>(host.load_u32(owner, 0x38));
  if (index > limit) {
    return;
  }
  const Handle owner_array = host.load_u64(owner, 0x30);
  if (host.load_u64(owner_array,
                    static_cast<uint32_t>(index) * 8u) != g2 + 0x30) {
    return;
  }

  const uint32_t count = host.load_u32(board, 0x318);
  const Handle data = host.load_u64(board, 0x310);
  Handle snapshot = kNull;
  if (count != 0) {
    snapshot =
        host.call(kFnArrayReserve,
                  {Arg::u32(8), Arg::u32(8), Arg::u32(count), Arg::u32(0),
                   Arg::local_ptr(0x50), Arg::u32(count),
                   Arg::local_ptr(0x5c)})
            .as_handle();
    host.call(kFnArrayCopy, {Arg::handle(snapshot), Arg::handle(data),
                             Arg::u32(count)});
  }

  const double scale = static_cast<double>(cmd.f32(0xc0));
  const double offset_x = cmd.f64(0xa8);
  const double offset_y = cmd.f64(0xb0);
  const double offset_z = cmd.f64(0xb8);

  for (uint32_t i = 0; i < count; ++i) {
    const Handle glass = host.load_u64(snapshot, i * 8u);
    if (glass == kNull) {
      continue;
    }
    if (!host.weak_object_valid(glass)) {
      continue;
    }
    const Handle comp = host.load_u64(glass, 0x1b8);
    [[maybe_unused]] double px = offset_x;
    [[maybe_unused]] double py = offset_y;
    [[maybe_unused]] double pz = offset_z;
    if (comp != kNull) {
      // [comp+0x210] is a 16-byte {x,y} pair; [comp+0x220] low 8 bytes are z.
      px = host.load_f64(comp, 0x210) + offset_x;
      py = host.load_f64(comp, 0x218) + offset_y;
      pz = host.load_f64(comp, 0x220) + offset_z;
    }

    [[maybe_unused]] double rx = 0.0;
    [[maybe_unused]] double ry = 0.0;
    [[maybe_unused]] double rz = 0.0;
    if (comp != kNull) {
      // Instruction order in 0x144d6d0dd: two 16-byte loads at +0x1f0,
      // null cache check / allocation, then the 16-byte load at +0x200.
      const double lo0 = host.load_f64(comp, 0x1f0);
      const double lo1 = host.load_f64(comp, 0x1f8);
      Handle cache = host.load_u64(comp, 0x1d8);
      const double hi0 = host.load_f64(comp, 0x200);
      const double hi1 = host.load_f64(comp, 0x208);
      if (cache == kNull) {
        const Handle new_cache =
            host.call(kFnAlloc40, {Arg::u32(0x40)}).as_handle();
        cache = new_cache;
        if (new_cache != kNull) {
          // Defaults copied from 0x14862d470 (0,0), 0x14862d480 (0,1),
          // 0x14862d388 (0,0), 0x14862d398 (0).
          host.store_f64(new_cache, 0x00, 0.0);
          host.store_f64(new_cache, 0x08, 0.0);
          host.store_f64(new_cache, 0x10, 0.0);
          host.store_f64(new_cache, 0x18, 1.0);
          host.store_f64(new_cache, 0x20, 0.0);
          host.store_f64(new_cache, 0x28, 0.0);
          host.store_f64(new_cache, 0x30, 0.0);
        }
        // Original: *(&comp+0x1d8) = new_cache; free(old=null); free(null).
        host.store_u64(comp, 0x1d8, new_cache);
        host.call(kFnFree40, {Arg::handle(kNull), Arg::u32(0x40)});
        host.call(kFnFree40, {Arg::handle(kNull), Arg::u32(0x40)});
        cache = host.load_u64(comp, 0x1d8);
      }
      const double c0 = host.load_f64(cache, 0x00);
      const double c1 = host.load_f64(cache, 0x08);
      const double c2 = host.load_f64(cache, 0x10);
      const double c3 = host.load_f64(cache, 0x18);
      if (c2 != hi0 || c3 != hi1 || c0 != lo0 || c1 != lo1) {
        host.store_f64(cache, 0x00, lo0);
        host.store_f64(cache, 0x08, lo1);
        host.store_f64(cache, 0x10, hi0);
        host.store_f64(cache, 0x18, hi1);
        const Handle transformed =
            host.call(kFnQuatTransform,
                      {Arg::local_ptr(0x60), Arg::local_ptr(0x48)})
                .as_handle();
        const double v0 = host.load_f64(transformed, 0x00);
        const double v1 = host.load_f64(transformed, 0x08);
        const double v2 = host.load_f64(transformed, 0x10);
        host.store_f64(cache, 0x20, v0);
        host.store_f64(cache, 0x28, v1);
        host.store_f64(cache, 0x30, v2);
      }
      rx = host.load_f64(cache, 0x20);
      ry = host.load_f64(cache, 0x28);
      rz = host.load_f64(cache, 0x30);
    } else {
      // Defaults 0x14862d388 (two doubles 0,0) / 0x14862d398 (0.0): a no-op
      // transform of (0,0,0).
      rx = 0.0;
      ry = 0.0;
      rz = 0.0;
    }

    // Stack-local transform/spawn tuples ([rbp-0x10], [rbp], [rbp+0x10],
    // [rbp+0x20]) are built from rx/ry/rz/scale above; no game state is read.
    host.call(kFnCombineTransform,
              {Arg::local_ptr(0x1b0), Arg::local_ptr(0x60)});
    host.call(kFnInitSpawnParams, {Arg::local_ptr(0x240)});
    const Handle spawn_ctx =
        host.call(kFnSpawnContext, {Arg::u32(0)}).as_handle();
    const Handle spawned =
        host.call(kFnSpawnActor,
                  {Arg::handle(world), Arg::handle(spawn_ctx),
                   Arg::local_ptr(0x1e0), Arg::local_ptr(0x240)})
            .as_handle();
    if (spawned != kNull) {
      const Handle actor = host.load_u64(spawned, 0x2a8);
      host.virtual_call(actor, 0xaf8, {Arg::handle(effect)});
      host.call(kFnActorSetup1, {Arg::handle(actor), Arg::u32(0)});
      host.call(kFnActorSetup2, {Arg::handle(actor)});
      const float duration_bits_f =
          f32_from_bits(host.call(kFnEffectDuration,
                                  {Arg::handle(effect)}).as_u32());
      // maxss xmm0, 0.01f (dst=duration, src=0.01) then addss 0.1f.
      const float floored =
          (duration_bits_f > 0.01f) ? duration_bits_f : 0.01f;
      const float spawn_seconds = floored + 0.1f;
      host.virtual_call(spawned, 0x3e0, {Arg::f32(spawn_seconds)});
    }
    host.call(kFnRemoveGlass,
              {Arg::handle(board), Arg::handle(glass)});
    (void)scale;
  }
  if (snapshot != kNull) {
    host.call(kFnArrayFree, {Arg::handle(snapshot)});
  }
}

// CountUpFamAlcoholMax.Execute (0x144d69520)
bool exec_count_up_alcohol_max(CommandBytes& cmd, Host& host) {
  cmd.set_u64(0xe0, 0);
  cmd.set_u32(0xe8, 0);

  const Handle step_sound = resolve_instanced_effect(cmd, host, 0xa0);
  gate_retain(host, step_sound);
  cmd.set_u64(0xd0, step_sound);

  Handle target = kNull;
  const Handle ctx =
      host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
  if (ctx != kNull) {
    const Handle scene =
        host.call(kFnResolveContext, {Arg::handle(ctx)}).as_handle();
    if (scene != kNull) {
      const Handle holder = host.load_u64(scene, 0xb8);
      if (holder != kNull) {
        const bool gate = host.global_retain_gate();
        target = host.load_u64(holder, 0x340);
        if (gate && target != kNull) {
          host.call(kFnRetain, {Arg::handle(target)});
        }
      }
    }
  }

  cmd.set_u64(0xec, 0xFFFFFFFFFFFFFFFFULL);
  host.virtual_call_on_command(
      cmd, 0x2e8,
      {Arg::handle(target), Arg::cmd_ptr(0xec), Arg::cmd_ptr(0xf0)});

  if (target == kNull) {
    return false;
  }
  const int32_t min_count = cmd.i32(0xec);
  if (min_count == -1) {
    return false;
  }
  if (min_count >= cmd.i32(0xf0)) {
    return false;
  }

  gate_retain(host, target);
  host.call(kFnWeakAssign,
            {Arg::cmd_ptr(0xb4), Arg::local_ptr(0x40)});
  gate_retain(host, step_sound);
  host.call(kFnWeakAssign,
            {Arg::cmd_ptr(0xc4), Arg::local_ptr(0x40)});
  const Handle actor =
      host.call(kFnGetTarget, {Arg::command(), Arg::u32(0)}).as_handle();
  gate_retain(host, actor);
  host.call(kFnWeakAssign,
            {Arg::cmd_ptr(0xbc), Arg::local_ptr(0x40)});

  if (host.call(kFnRootFlag, {Arg::command()}).as_bool()) {
    const int32_t wanted = cmd.i32(0xf0);
    const int32_t current =
        static_cast<int32_t>(host.load_u32(target, 0x12c));
    if (current != wanted) {
      host.call(kFnApplyAlcoholMax,
                {Arg::handle(target), Arg::i32(wanted)});
    }
    return false;
  }

  host.call(kFnApplyAlcoholMax,
            {Arg::handle(target), Arg::i32(min_count)});
  cmd.set_u32(0xf4, cmd.u32(0xec));
  const uint64_t tick = host.load_u64(ctx, 0x868);
  cmd.set_u64(0xf8, tick);
  cmd.set_u64(0x100, 0xBFF0000000000000ULL);  // -1.0 double
  host.call(kFnArmTimer, {Arg::command()});
  host.call(kFnCountUpTick, {Arg::command()});
  return true;
}

// RemoveAllGlasses.Execute (0x144d6d3d0)
void exec_remove_all_glasses(CommandBytes& cmd, Host& host) {
  (void)cmd;
  const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
  if (root == kNull) {
    return;
  }
  const Handle ui =
      host.call(kFnUiFromRoot1e0, {Arg::handle(root)}).as_handle();
  if (ui == kNull) {
    return;
  }
  const bool gate = host.global_retain_gate();
  const Handle board = host.load_u64(ui, 0x1e8);
  if (gate) {
    if (board == kNull) {
      return;
    }
    host.call(kFnRetain, {Arg::handle(board)});
  }
  if (board == kNull) {
    return;
  }
  if (!host.weak_object_valid(board)) {
    return;
  }
  const Handle data = host.load_u64(board, 0x310);
  const uint32_t count = host.load_u32(board, 0x318);
  Handle snapshot = kNull;
  if (count != 0) {
    snapshot =
        host.call(kFnArrayReserve,
                  {Arg::u32(8), Arg::u32(8), Arg::u32(count), Arg::u32(0),
                   Arg::local_ptr(0x40), Arg::u32(count),
                   Arg::local_ptr(0x4c)})
            .as_handle();
    host.call(kFnArrayCopy, {Arg::handle(snapshot), Arg::handle(data),
                             Arg::u32(count)});
  }
  for (uint32_t i = 0; i < count; ++i) {
    const Handle glass = host.load_u64(snapshot, i * 8u);
    if (glass == kNull) {
      continue;
    }
    if (!host.weak_object_valid(glass)) {
      continue;
    }
    host.call(kFnRemoveGlass,
              {Arg::handle(board), Arg::handle(glass)});
  }
  if (snapshot != kNull) {
    host.call(kFnArrayFree, {Arg::handle(snapshot)});
  }
}

// SetGlassLabel.Execute (0x144d6d800)
void exec_set_glass_label(CommandBytes& cmd, Host& host) {
  const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
  if (root == kNull) {
    return;
  }
  const Handle ui =
      host.call(kFnUiFromRoot1e0, {Arg::handle(root)}).as_handle();
  if (ui == kNull) {
    return;
  }
  const Handle board = host.load_u64(ui, 0x1e8);
  if (board == kNull) {
    return;
  }
  gate_retain(host, board);
  if (!host.weak_object_valid(board)) {
    return;
  }
  const int32_t count =
      static_cast<int32_t>(host.load_u32(board, 0x318));
  const Handle data = host.load_u64(board, 0x310);
  for (int32_t i = 0; i < count; ++i) {
    const Handle glass =
        host.load_u64(data, static_cast<uint32_t>(i) * 8u);
    if (glass == kNull) {
      continue;
    }
    if (!host.weak_object_valid(glass)) {
      continue;
    }
    const Handle label = host.load_u64(glass, 0x2e0);
    if (label == kNull) {
      continue;
    }
    if (host.load_u32(label, 0x34) == cmd.u32(0x98)) {
      host.call(kFnSetGlassLabel,
                {Arg::handle(glass), Arg::cmd_ptr(0xa0)});
    }
  }
}

// HideBoard.Execute (0x144d72f90)
void exec_hide_board(CommandBytes& cmd, Host& host) {
  const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
  if (root == kNull) {
    return;
  }
  const Handle ui =
      host.call(kFnUiFromRoot1e0, {Arg::handle(root)}).as_handle();
  if (ui == kNull) {
    return;
  }
  const Handle comp = host.load_u64(ui, 0x2a8);
  if (comp == kNull) {
    return;
  }
  const Handle inner = host.load_u64(comp, 0x10);
  const Handle fname_buf =
      host.call(kFnMakeFNameAscii,
                {Arg::local_ptr(0x38), Arg::u32(0xe),
                 Arg::string_literal(0x1478445c0ULL, "ChobiHideBoard"),
                 Arg::u32(1)})
          .as_handle();
  const uint64_t fname = host.load_u64(fname_buf, 0);
  if (!host.virtual_call(inner, 0x3c8, {Arg::fname(fname)}).as_bool()) {
    return;
  }
  host.call(kFnHideBoardEffect,
            {Arg::handle(comp), Arg::f32(cmd.f32(0x98))});
}

// ShowBoard.Execute (0x144d74790)
void exec_show_board(CommandBytes& cmd, Host& host) {
  const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
  if (root == kNull) {
    return;
  }
  const Handle ui =
      host.call(kFnUiFromRoot1e0, {Arg::handle(root)}).as_handle();
  if (ui == kNull) {
    return;
  }
  const Handle comp = host.load_u64(ui, 0x2a8);
  if (comp == kNull) {
    return;
  }
  const Handle inner = host.load_u64(comp, 0x10);
  const Handle fname_buf =
      host.call(kFnMakeFNameAscii,
                {Arg::local_ptr(0x38), Arg::u32(0xe),
                 Arg::string_literal(0x1478447e0ULL, "ChobiShowBoard"),
                 Arg::u32(1)})
          .as_handle();
  const uint64_t fname = host.load_u64(fname_buf, 0);
  if (!host.virtual_call(inner, 0x3c8, {Arg::fname(fname)}).as_bool()) {
    return;
  }
  host.call(kFnShowBoardEffect,
            {Arg::handle(comp), Arg::f32(cmd.f32(0x98))});
}

// ShowBoardPlayerAlcoholMaxPreview.Execute (0x144d717a0)
bool exec_show_board_preview(CommandBytes& cmd, Host& host) {
  const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
  if (root == kNull) {
    host.virtual_call_on_command(cmd, 0x170, {});
    return false;
  }
  const Handle ui =
      host.call(kFnUiFromRoot1e8, {Arg::handle(root)}).as_handle();
  const Handle ctx =
      host.virtual_call_on_command(cmd, 0x170, {}).as_handle();
  if (ui == kNull || ctx == kNull) {
    return false;
  }
  if (!host
           .call_with_context(kFnPreviewRange,
                              {Arg::handle(ui), Arg::cmd_ptr(0xd0),
                               Arg::cmd_ptr(0xd4)},
                              cmd)
           .as_bool()) {
    return false;
  }
  if (cmd.i32(0xd0) >= cmd.i32(0xd4)) {
    return false;
  }
  if (host.call(kFnRootFlag, {Arg::command()}).as_bool()) {
    host.call(kFnPreviewCancel,
              {Arg::handle(ui), Arg::i32(cmd.i32(0xd4))});
    return false;
  }
  // comiss xmm6(0.0), [cmd+0x98]; jae cancel (ordered 0.0 >= duration).
  const float duration = cmd.f32(0x98);
  if (0.0f >= duration) {
    host.call(kFnPreviewCancel,
              {Arg::handle(ui), Arg::i32(cmd.i32(0xd4))});
    return false;
  }

  const Handle step_sound = resolve_instanced_effect(cmd, host, 0xa0);
  gate_retain(host, step_sound);
  cmd.set_u64(0xb8, step_sound);

  const bool gate = host.global_retain_gate();
  if (gate) {
    host.call(kFnRetain, {Arg::handle(ctx)});
  }
  host.call(kFnWeakAssign,
            {Arg::cmd_ptr(0xc0), Arg::local_ptr(0x50)});
  cmd.set_u32(0xd8, cmd.u32(0xd0));
  cmd.set_u64(0xdc, 0);
  const uint64_t tick = host.load_u64(ctx, 0x858);
  cmd.set_u64(0xe8, tick);
  host.call(kFnArmTimer, {Arg::command()});
  host.call(kFnPreviewTick, {Arg::command()});
  return true;
}

}  // namespace

// ---------------------------------------------------------------------------
// CommandBytes
// ---------------------------------------------------------------------------

uint8_t CommandBytes::u8(std::size_t offset) const {
  return offset < kSize ? bytes[offset] : uint8_t{0};
}

uint32_t CommandBytes::u32(std::size_t offset) const {
  if (offset + 4 > kSize) {
    return 0;
  }
  return static_cast<uint32_t>(bytes[offset]) |
         (static_cast<uint32_t>(bytes[offset + 1]) << 8) |
         (static_cast<uint32_t>(bytes[offset + 2]) << 16) |
         (static_cast<uint32_t>(bytes[offset + 3]) << 24);
}

int32_t CommandBytes::i32(std::size_t offset) const {
  return static_cast<int32_t>(u32(offset));
}

uint64_t CommandBytes::u64(std::size_t offset) const {
  if (offset + 8 > kSize) {
    return 0;
  }
  return static_cast<uint64_t>(u32(offset)) |
         (static_cast<uint64_t>(u32(offset + 4)) << 32);
}

float CommandBytes::f32(std::size_t offset) const {
  return f32_from_bits(u32(offset));
}

double CommandBytes::f64(std::size_t offset) const {
  return f64_from_bits(u64(offset));
}

void CommandBytes::set_u8(std::size_t offset, uint8_t value) {
  if (offset < kSize) {
    bytes[offset] = value;
  }
}

void CommandBytes::set_u32(std::size_t offset, uint32_t value) {
  if (offset + 4 > kSize) {
    return;
  }
  bytes[offset] = static_cast<uint8_t>(value & 0xFFu);
  bytes[offset + 1] = static_cast<uint8_t>((value >> 8) & 0xFFu);
  bytes[offset + 2] = static_cast<uint8_t>((value >> 16) & 0xFFu);
  bytes[offset + 3] = static_cast<uint8_t>((value >> 24) & 0xFFu);
}

void CommandBytes::set_i32(std::size_t offset, int32_t value) {
  set_u32(offset, static_cast<uint32_t>(value));
}

void CommandBytes::set_u64(std::size_t offset, uint64_t value) {
  if (offset + 8 > kSize) {
    return;
  }
  set_u32(offset, static_cast<uint32_t>(value & 0xFFFFFFFFu));
  set_u32(offset + 4, static_cast<uint32_t>(value >> 32));
}

void CommandBytes::set_f32(std::size_t offset, float value) {
  set_u32(offset, f32_to_bits(value));
}

void CommandBytes::set_f64(std::size_t offset, double value) {
  set_u64(offset, f64_to_bits(value));
}

void CommandBytes::write_zero(std::size_t offset, std::size_t count) {
  for (std::size_t i = 0; i < count && offset + i < kSize; ++i) {
    bytes[offset + i] = 0;
  }
}

// ---------------------------------------------------------------------------
// Arg
// ---------------------------------------------------------------------------

Arg Arg::handle(Handle value) {
  Arg a;
  a.kind = ArgKind::Handle;
  a.u = value;
  return a;
}

Arg Arg::command() {
  Arg a;
  a.kind = ArgKind::Command;
  return a;
}

Arg Arg::cmd_ptr(uint32_t offset) {
  Arg a;
  a.kind = ArgKind::CmdPtr;
  a.aux = offset;
  return a;
}

Arg Arg::local_ptr(uint32_t offset) {
  Arg a;
  a.kind = ArgKind::LocalPtr;
  a.aux = offset;
  return a;
}

Arg Arg::u8(uint8_t value) {
  Arg a;
  a.kind = ArgKind::U8;
  a.u = value;
  return a;
}

Arg Arg::u32(uint32_t value) {
  Arg a;
  a.kind = ArgKind::U32;
  a.u = value;
  return a;
}

Arg Arg::i32(int32_t value) {
  Arg a;
  a.kind = ArgKind::I32;
  a.u = static_cast<uint32_t>(value);
  return a;
}

Arg Arg::u64(uint64_t value) {
  Arg a;
  a.kind = ArgKind::U64;
  a.u = value;
  return a;
}

Arg Arg::f32(float value) {
  Arg a;
  a.kind = ArgKind::F32;
  a.u = f32_to_bits(value);
  return a;
}

Arg Arg::fname(uint64_t value) {
  Arg a;
  a.kind = ArgKind::FName;
  a.u = value;
  return a;
}

Arg Arg::string_literal(uint64_t va, std::string_view value) {
  Arg a;
  a.kind = ArgKind::StringLiteral;
  a.u = va;
  a.text.assign(value.data(), value.size());
  return a;
}

// ---------------------------------------------------------------------------
// Handler table (sorted by class name; matches the generated manifest)
// ---------------------------------------------------------------------------

const std::vector<HandlerInfo>& handlers() {
  static const std::vector<HandlerInfo> kHandlers = {
      {"BCS_ChobiCommand_AddGlass", "AddGlass", "glass_add",
       0x144d6cc20ULL, 178, 0x144d6cbe0ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ArrangeGlassesSymmetric",
       "ArrangeGlassesSymmetric", "glass_arrange_symmetric",
       0x144d6cd10ULL, 164, 0x144d6cce0ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_BreakAllGlasses", "BreakAllGlasses",
       "glass_break_all", 0x144d6ce20ULL, 1395, 0x144d6cdc0ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_CountUpFamAlcoholMax", "CountUpFamAlcoholMax",
       "alcohol_max_count_up", 0x144d69520ULL, 589, 0x144d69380ULL,
       ReturnContract::ConditionalYield},
      {"BCS_ChobiCommand_HideBoard", "HideBoard", "board_hide",
       0x144d72f90ULL, 151, 0x144d72f60ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_RemoveAllGlasses", "RemoveAllGlasses",
       "glass_remove_all", 0x144d6d3d0ULL, 421, 0x144d6d3a0ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_SetGlassLabel", "SetGlassLabel",
       "glass_set_label", 0x144d6d800ULL, 319, 0x144d6d7c0ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ShowBoard", "ShowBoard", "board_show",
       0x144d74790ULL, 151, 0x144d74760ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ShowBoardPlayerAlcoholMaxPreview",
       "ShowBoardPlayerAlcoholMaxPreview", "board_alcohol_max_preview",
       0x144d717a0ULL, 440, 0x144d716a0ULL,
       ReturnContract::ConditionalYield},
  };
  return kHandlers;
}

const HandlerInfo* find_handler(std::string_view class_name) {
  return find_handler_impl(class_name);
}

bool initialize_command(std::string_view class_name, CommandBytes& cmd) {
  if (find_handler_impl(class_name) == nullptr) {
    return false;
  }
  cmd.bytes.fill(0);
  if (class_name == "BCS_ChobiCommand_AddGlass") {
    cmd.set_i32(0x98, 0);
    cmd.set_u8(0x9c, 0);
  } else if (class_name == "BCS_ChobiCommand_ArrangeGlassesSymmetric") {
    cmd.set_u32(0x98, 0x40000000u);  // SpacingScale = 2.0f
  } else if (class_name == "BCS_ChobiCommand_BreakAllGlasses") {
    cmd.write_zero(0x98, 16);  // FInstancedStruct init helper
    cmd.set_u64(0xa8, 0);
    cmd.set_u64(0xb0, 0);
    cmd.set_u64(0xb8, 0x4034000000000000ULL);  // Offset.z = 20.0 double
    cmd.set_u32(0xc0, 0x3d75c28fu);            // Scale = 0.06f
  } else if (class_name == "BCS_ChobiCommand_RemoveAllGlasses") {
    // No explicit parameter defaults beyond base ctor.
  } else if (class_name == "BCS_ChobiCommand_SetGlassLabel") {
    cmd.set_i32(0x98, 0);
    // FText helper 0x1411e5940: shared empty-text ref at +0xa0 (host opaque),
    // flags dword at +0xa8 = 0.  Zero fill already clears both.
  } else if (class_name == "BCS_ChobiCommand_HideBoard" ||
             class_name == "BCS_ChobiCommand_ShowBoard") {
    cmd.set_u32(0x98, 0x3f800000u);  // Speed = 1.0f
  } else if (class_name == "BCS_ChobiCommand_CountUpFamAlcoholMax") {
    cmd.set_u32(0x98, 0x3f800000u);  // Duration = 1.0f
    cmd.set_u8(0x9c, 1);             // WaitForFade = true
    cmd.write_zero(0xa0, 16);        // FInstancedStruct init helper
    cmd.set_u64(0xb0, 9);            // MaxStepSounds = 9 (qword store)
    cmd.set_u64(0xb8, 0);
    cmd.set_u64(0xc0, 0);
    cmd.set_u32(0xc8, 0);
    cmd.set_u64(0xd0, 0);
    cmd.set_u64(0xd8, 0);
    cmd.set_u64(0xe0, 0);
    cmd.set_u32(0xe8, 0);
    cmd.set_u64(0xec, 0xFFFFFFFFFFFFFFFFULL);
    cmd.set_u32(0xf4, 0xFFFFFFFFu);
    cmd.set_u64(0xf8, 0);
    cmd.set_u64(0x100, 0xBFF0000000000000ULL);  // -1.0 double
  } else if (class_name ==
             "BCS_ChobiCommand_ShowBoardPlayerAlcoholMaxPreview") {
    cmd.set_u32(0x98, 0x3f800000u);  // Duration = 1.0f
    cmd.write_zero(0xa0, 16);        // FInstancedStruct init helper
    cmd.set_u32(0xb0, 9);            // MaxStepSounds = 9 (dword store)
    cmd.set_u64(0xb8, 0);
    cmd.set_u64(0xc0, 0);
    cmd.set_u64(0xc8, 0);
    cmd.set_u64(0xd0, 0xFFFFFFFFFFFFFFFFULL);
    cmd.set_u32(0xd8, 0xFFFFFFFFu);
    cmd.set_u64(0xdc, 0);
    cmd.set_u64(0xe8, 0);
  }
  return true;
}

ExecResult execute_handler(std::string_view class_name, CommandBytes& cmd,
                           Host& host) {
  const HandlerInfo* info = find_handler_impl(class_name);
  if (info == nullptr) {
    return ExecResult{false, false, false};
  }
  ExecResult out{true, true, false};
  const std::string_view name = info->short_name;
  if (name == "AddGlass") {
    exec_add_glass(cmd, host);
  } else if (name == "ArrangeGlassesSymmetric") {
    exec_arrange_symmetric(cmd, host);
  } else if (name == "BreakAllGlasses") {
    exec_break_all_glasses(cmd, host);
  } else if (name == "CountUpFamAlcoholMax") {
    out.yield = exec_count_up_alcohol_max(cmd, host);
  } else if (name == "HideBoard") {
    exec_hide_board(cmd, host);
  } else if (name == "RemoveAllGlasses") {
    exec_remove_all_glasses(cmd, host);
  } else if (name == "SetGlassLabel") {
    exec_set_glass_label(cmd, host);
  } else if (name == "ShowBoard") {
    exec_show_board(cmd, host);
  } else if (name == "ShowBoardPlayerAlcoholMaxPreview") {
    out.yield = exec_show_board_preview(cmd, host);
  }
  return out;
}

}  // namespace recovered_bcs_glass_board
}  // namespace story
}  // namespace dg
