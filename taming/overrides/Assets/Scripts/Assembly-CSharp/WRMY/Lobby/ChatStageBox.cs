using System;
using System.Collections;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

namespace WRMY.Lobby
{
	public class ChatStageBox : MonoBehaviour
	{
		private static readonly string[] PartNames = new string[5] { "ArinBox", "NormalBox", "NarrationBox", "NameText", "DialogueText" };

		private RectTransform[] _parts;

		private Transform _standing;

		private Vector2[] _lastSet;

		private Vector2[] _applied;

		private void Awake()
		{
			_parts = new RectTransform[PartNames.Length];
			_lastSet = new Vector2[PartNames.Length];
			_applied = new Vector2[PartNames.Length];
			for (int i = 0; i < PartNames.Length; i++)
			{
				_parts[i] = base.transform.Find(PartNames[i]) as RectTransform;
				if (_parts[i] != null)
				{
					_lastSet[i] = _parts[i].anchoredPosition;
				}
			}
			_standing = base.transform.Find("StandingCG");
		}

		private string Lead(string cast)
		{
			if (cast == null || _standing == null)
			{
				return cast;
			}
			foreach (Transform item in _standing)
			{
				if (!item.gameObject.activeInHierarchy)
				{
					continue;
				}
				string name = item.name;
				if (name.Length <= cast.Length)
				{
					continue;
				}
				if (!name.StartsWith(cast, StringComparison.OrdinalIgnoreCase))
				{
					continue;
				}
				if (!ChatStage.TryGet(name, out var _))
				{
					continue;
				}
				return name;
			}
			return cast;
		}

		private void LateUpdate()
		{
			string cast = null;
			if (ChatStage.Active)
			{
				cast = Lead(ChatStage.Cast);
			}
			else if (ChatStage.Preview)
			{
				cast = ChatStage.PreviewCast;
			}
			Vector2 offset = Vector2.zero;
			if (cast != null && ChatStage.TryGet(cast, out var layout))
			{
				offset = layout.boxOffset;
			}
			for (int i = 0; i < _parts.Length; i++)
			{
				if (_parts[i] == null)
				{
					continue;
				}
				Vector2 current = _parts[i].anchoredPosition;
				Vector2 basePos;
				if (Vector2.SqrMagnitude(current - _lastSet[i]) < 9.9999994E-11f)
				{
					basePos = current - _applied[i];
				}
				else
				{
					basePos = current;
				}
				Vector2 target = basePos + offset;
				if (Vector2.SqrMagnitude(target - current) >= 9.9999994E-11f)
				{
					_parts[i].anchoredPosition = target;
				}
				_lastSet[i] = target;
				_applied[i] = offset;
			}
		}

		private void OnDestroy()
		{
			if (_parts == null)
			{
				return;
			}
			for (int i = 0; i < _parts.Length; i++)
			{
				if (_parts[i] == null)
				{
					continue;
				}
				Vector2 current = _parts[i].anchoredPosition;
				if (Vector2.SqrMagnitude(current - _lastSet[i]) < 9.9999994E-11f)
				{
					_parts[i].anchoredPosition = current - _applied[i];
				}
			}
		}
	}
}
