using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;
using WRMY.Lobby;
using Debug = UnityEngine.Debug;

public class PlayerManager : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CFadeTransition_003Ed__18 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public PlayerManager _003C_003E4__this;

		public Image newPlayer;

		public float duration;

		private float _003Celapsed_003E5__2;

		private Color _003CcurrentColor_003E5__3;

		private Color _003CnewColor_003E5__4;

		object IEnumerator<object>.Current
		{
			[DebuggerHidden]
			get
			{
				return _003C_003E2__current;
			}
		}

		object IEnumerator.Current
		{
			[DebuggerHidden]
			get
			{
				return _003C_003E2__current;
			}
		}

		[DebuggerHidden]
		public _003CFadeTransition_003Ed__18(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private unsafe bool MoveNext()
		{
			//IL_0014: Expected I4, but got I8
			//IL_012d: Expected I4, but got I8
			//IL_0398: Expected I4, but got Obj
			//IL_00d4: Expected VT, but got I
			//IL_00f7: Expected VT, but got F4
			//IL_00bf: Expected VT, but got F4
			//IL_034f: Expected VT, but got Ref
			//IL_0273: Expected F4, but got I4
			//IL_0331: Expected VT, but got Ref
			//IL_0216: Expected F4, but got I4
			//IL_0287: Expected VT, but got Ref
			//IL_022d: Expected VT, but got Ref
			PlayerManager playerManager = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					playerManager.fadingToPlayer = newPlayer;
					_003Celapsed_003E5__2 = 0f;
					Color color;
					if (playerManager.currentActivePlayer != null)
					{
						if ((object)playerManager.currentActivePlayer == null)
						{
							goto IL_038a;
						}
						color = (Color)playerManager.currentActivePlayer.color.r;
					}
					else
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
						color = (Color)0;
					}
					_003CcurrentColor_003E5__3 = color;
					if ((object)newPlayer != null)
					{
						_003CnewColor_003E5__4 = (Color)newPlayer.color.r;
						goto IL_03ed;
					}
				}
				goto IL_038a;
			}
			if (_003C_003E1__state != 1)
			{
				goto IL_037c;
			}
			_003C_003E1__state = -1;
			goto IL_03ed;
			IL_038a:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_037c:
			return false;
			IL_03ed:
			Color color2 = default;
			if (duration > _003Celapsed_003E5__2)
			{
				float deltaTime = Time.deltaTime;
				float num = (_003Celapsed_003E5__2 = deltaTime + _003Celapsed_003E5__2) / duration;
				if ((object)_003C_003E4__this != null)
				{
					if (playerManager.currentActivePlayer != null)
					{
						float num2;
						if (0f > num)
						{
							num2 = 0f;
						}
						else
						{
							num2 = ((num > 1f) ? 1f : num);
						}
						float num3 = num2 * -1f;
						float num4 = num3 + 1f;
						if ((object)playerManager.currentActivePlayer == null)
						{
							goto IL_038a;
						}
						playerManager.currentActivePlayer.color = (Color)(&color2);
						color2 = _003CcurrentColor_003E5__3;
					}
					if (!(0f > num))
					{
						if (num > 1f)
						{
							num = 1f;
						}
					}
					else
					{
						num = 0f;
					}
					if ((object)newPlayer != null)
					{
						newPlayer.color = (Color)(&color2);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			else if ((object)_003C_003E4__this != null)
			{
				if (playerManager.currentActivePlayer != null)
				{
					_ = 0;
					if ((object)playerManager.currentActivePlayer == null)
					{
						goto IL_038a;
					}
					playerManager.currentActivePlayer.color = (Color)(&color2);
					color2 = _003CcurrentColor_003E5__3;
				}
				_ = 1065353216;
				if ((object)newPlayer != null)
				{
					newPlayer.color = (Color)(&color2);
					playerManager.currentActivePlayer = newPlayer;
					playerManager.fadingToPlayer = null;
					playerManager.currentFadeCoroutine = null;
					goto IL_037c;
				}
			}
			goto IL_038a;
		}

		bool IEnumerator.MoveNext()
		{
			//ILSpy generated this explicit interface implementation from .override directive in MoveNext
			return this.MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			NotSupportedException ex = new NotSupportedException();
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			throw ex;
		}
	}

	[CompilerGenerated]
	private sealed class _003CWaitUntilArrived_003Ed__16 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public PlayerManager _003C_003E4__this;

		object IEnumerator<object>.Current
		{
			[DebuggerHidden]
			get
			{
				return _003C_003E2__current;
			}
		}

		object IEnumerator.Current
		{
			[DebuggerHidden]
			get
			{
				return _003C_003E2__current;
			}
		}

		[DebuggerHidden]
		public _003CWaitUntilArrived_003Ed__16(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			//IL_00e1: Expected I4, but got I8
			//IL_0039: Expected Obj, but got I4
			//IL_0079: Expected I4, but got I8
			//IL_0107: Expected I4, but got Obj
			PlayerManager playerManager = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (flag || (nint)obj == 1)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					if (playerManager.currentFadeCoroutine != null)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 2;
						return true;
					}
				}
				return false;
			}
			_003C_003E1__state = -1;
			_003C_003E2__current = null;
			_003C_003E1__state = 1;
			return true;
		}

		bool IEnumerator.MoveNext()
		{
			//ILSpy generated this explicit interface implementation from .override directive in MoveNext
			return this.MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			NotSupportedException ex = new NotSupportedException();
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			throw ex;
		}
	}

	[Header("Player Image List")]
	[Header("Lobby")]
	public List<MapPlayerData> lPlayers;

	[Header("Hall")]
	public List<MapPlayerData> hPlayers;

	[Header("LaundryRoom")]
	public List<MapPlayerData> lDPlayers;

	[Header("WL12")]
	public List<MapPlayerData> wl12Players;

	[Header("WL345")]
	public List<MapPlayerData> wl345Players;

	[Header("ML12")]
	public List<MapPlayerData> ml12Players;

	[Header("ML345")]
	public List<MapPlayerData> ml345Players;

	private Dictionary<string, Image> players;

	private Coroutine currentFadeCoroutine;

	private Image currentActivePlayer;

	private Image fadingToPlayer;

	public float fadeDuration;

	[Header("Other Script References")]
	[SerializeField]
	private SoundManager soundManager;

	private void Start()
	{
		//IL_008d: Expected I, but got Obj
		//IL_00bd: Expected I, but got Obj
		InitializePlayers(lPlayers);
		InitializePlayers(hPlayers);
		InitializePlayers(lDPlayers);
		InitializePlayers(wl12Players);
		InitializePlayers(wl345Players);
		InitializePlayers(ml12Players);
		InitializePlayers(ml345Players);
		if (players.ContainsKey("L3"))
		{
			object obj = ((Dictionary<object, object>)(object)players)[(object)"L3"];
			nint num = (nint)obj;
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v246 @ r8_v12 (Il2CppClass<System.Object>)+298] (should have been resolved before IL gen)");
			object obj2 = ((Dictionary<object, object>)(object)players)[(object)"L3"];
			nint num2 = (nint)obj2;
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v248 @ r8_v15 (Il2CppClass<System.Object>)+2A8] (should have been resolved before IL gen)");
			object obj3 = ((Dictionary<object, object>)(object)players)[(object)"L3"];
			currentActivePlayer = (Image)obj3;
		}
	}

	private unsafe void InitializePlayers(List<MapPlayerData> playerList)
	{
		//IL_002e: Invalid comparison between VT and I4
		//IL_003c: Expected VT, but got Ref
		//IL_0061: Expected Obj, but got I
		//IL_0088: Invalid comparison between VT and I4
		//IL_00fc: Expected Obj, but got I
		//IL_0132: Expected Obj, but got I
		//IL_0171: Expected Obj, but got I
		//IL_01b8: Expected VT, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator2 = default;
		List<object>.Enumerator enumerator = enumerator2;
		List<object>.Enumerator enumerator4 = default;
		List<object>.Enumerator enumerator3 = enumerator4;
		List<object>.Enumerator enumerator5 = default;
		List<object>.Enumerator enumerator7 = default;
		while (true)
		{
			if (enumerator5.MoveNext())
			{
				bool flag = enumerator2 == (List<object>.Enumerator)(object)0;
				List<object>.Enumerator enumerator6 = (List<object>.Enumerator)(&enumerator5);
				if (!flag)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v139 @ stack_-28 (System.Collections.Generic.List`1<System.Object>+Enumerator<System.Object>)+18]");
					if (!((UnityEngine.Object)0 != null))
					{
						continue;
					}
					if (enumerator2 != (List<object>.Enumerator)(object)0)
					{
						if (!string.IsNullOrEmpty((string)enumerator2._current))
						{
							if (players == null)
							{
								throw new NullReferenceException();
							}
							Dictionary<string, Image> dictionary = players;
							object current = enumerator2._current;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v139 @ stack_-28 (System.Collections.Generic.List`1<System.Object>+Enumerator<System.Object>)+18]");
							((Dictionary<object, object>)(object)dictionary)[current] = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v139 @ stack_-28 (System.Collections.Generic.List`1<System.Object>+Enumerator<System.Object>)+18]");
							if ((nint)0 == 0)
							{
								throw new NullReferenceException();
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v139 @ stack_-28 (System.Collections.Generic.List`1<System.Object>+Enumerator<System.Object>)+18]");
							GameObject gameObject = ((Component)0).gameObject;
							if ((object)gameObject == null)
							{
								throw new NullReferenceException();
							}
							gameObject.SetActive(value: true);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v139 @ stack_-28 (System.Collections.Generic.List`1<System.Object>+Enumerator<System.Object>)+18]");
							object obj = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v139 @ stack_-28 (System.Collections.Generic.List`1<System.Object>+Enumerator<System.Object>)+18]");
							if ((nint)0 == 0)
							{
								break;
							}
							object obj2 = obj;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v449 @ r8_v13+298] (should have been resolved before IL gen)");
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v139 @ stack_-28 (System.Collections.Generic.List`1<System.Object>+Enumerator<System.Object>)+18]");
							List<object> list = ((List<object>.Enumerator)0)._list;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v472 @ r8_v15 (System.Collections.Generic.List`1<System.Object>)+2A8] (should have been resolved before IL gen)");
							enumerator = enumerator7;
							enumerator3 = enumerator7;
						}
						continue;
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
			((List<MapPlayerData>.Enumerator*)(&enumerator5))->Dispose();
			return;
		}
		throw new NullReferenceException();
	}

	public void ShowPlayer(string playerKey)
	{
		//IL_016e: Invalid comparison between F4 and I
		//IL_0015: Expected F4, but got I
		float num = fadeDuration;
		float num2 = fadeDuration;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44A40]");
		if (num2 < 0f)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44A40]");
			num = 0f;
		}
		float seconds = num + 0.05f;
		MapClickGuard.Hold(seconds);
		if (players.ContainsKey(playerKey))
		{
			if (currentFadeCoroutine != null)
			{
				StopCoroutine(currentFadeCoroutine);
				currentFadeCoroutine = null;
				FinishFade();
			}
			object obj = ((Dictionary<object, object>)(object)players)[(object)playerKey];
			if (currentActivePlayer != (UnityEngine.Object)obj)
			{
				soundManager.PlaySE(0);
				object newPlayer = ((Dictionary<object, object>)(object)players)[(object)playerKey];
				_003CFadeTransition_003Ed__18 obj2 = new _003CFadeTransition_003Ed__18(0);
				obj2._003C_003E1__state = 0;
				obj2._003C_003E4__this = this;
				obj2.newPlayer = (Image)newPlayer;
				obj2.duration = fadeDuration;
				Coroutine coroutine = StartCoroutine(obj2);
				currentFadeCoroutine = coroutine;
			}
		}
		else
		{
			string message = "Player key '" + playerKey + "' not found!";
			Debug.LogWarning(message);
		}
	}

	[IteratorStateMachine(typeof(_003CWaitUntilArrived_003Ed__16))]
	public IEnumerator WaitUntilArrived()
	{
		_003CWaitUntilArrived_003Ed__16 obj = new _003CWaitUntilArrived_003Ed__16(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	private unsafe void FinishFade()
	{
		//IL_00cf: Expected VT, but got Ref
		//IL_00a7: Expected VT, but got Ref
		if (fadingToPlayer != null)
		{
			object obj = default;
			if (currentActivePlayer != null && currentActivePlayer != fadingToPlayer)
			{
				Color color = currentActivePlayer.color;
				currentActivePlayer.color = (Color)(&obj);
			}
			Color color2 = fadingToPlayer.color;
			fadingToPlayer.color = (Color)(&obj);
			currentActivePlayer = fadingToPlayer;
			fadingToPlayer = null;
		}
	}

	[IteratorStateMachine(typeof(_003CFadeTransition_003Ed__18))]
	private IEnumerator FadeTransition(Image newPlayer, float duration)
	{
		_003CFadeTransition_003Ed__18 obj = new _003CFadeTransition_003Ed__18(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.newPlayer = newPlayer;
		obj.duration = duration;
		return obj;
	}

	public PlayerManager()
	{
		List<MapPlayerData> list = new List<MapPlayerData>();
		lPlayers = list;
		hPlayers = new List<MapPlayerData>();
		lDPlayers = new List<MapPlayerData>();
		wl12Players = new List<MapPlayerData>();
		wl345Players = new List<MapPlayerData>();
		ml12Players = new List<MapPlayerData>();
		ml345Players = new List<MapPlayerData>();
		players = new Dictionary<string, Image>();
		fadeDuration = 0.7f;
	}
}
