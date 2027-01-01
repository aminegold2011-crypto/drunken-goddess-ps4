using System;
using System.Collections.Generic;

namespace UnityEngine
{
    public class MonoBehaviour { }
    public class GameObject
    {
        public string name;
        public bool active;
        public bool everActivated;
        public GameObject(string n = "") { name = n; }
        public void SetActive(bool value) { active = value; if (value) everActivated = true; }
    }
    [AttributeUsage(AttributeTargets.Field)]
    public class HeaderAttribute : Attribute { public HeaderAttribute(string s) { } }
    [AttributeUsage(AttributeTargets.Field)]
    public class SerializeField : Attribute { }
    public static class Debug
    {
        public static readonly List<string> Logs = new List<string>();
        public static void Log(object message) { Logs.Add(Convert.ToString(message)); }
    }
    public class FadeInOut
    {
        public readonly List<string> LoadedScenes = new List<string>();
        public void FadeOutAndLoadScene(string scene) { LoadedScenes.Add(scene); }
    }
}

namespace UnityEngine.Events
{
    public delegate void UnityAction();
}

namespace UnityEngine.UI
{
    public class Button
    {
        public class ButtonClickedEvent
        {
            public readonly List<UnityEngine.Events.UnityAction> Listeners = new List<UnityEngine.Events.UnityAction>();
            public void AddListener(UnityEngine.Events.UnityAction call) { Listeners.Add(call); }
            public void RemoveListener(UnityEngine.Events.UnityAction call) { Listeners.Remove(call); }
            public void Invoke()
            {
                foreach (var l in Listeners.ToArray()) l();
            }
        }
        public ButtonClickedEvent onClick = new ButtonClickedEvent();
    }
    public class Text
    {
        public string text = "";
    }
}

namespace Cpp2ILInjected { }

namespace LockerMiniGame { }

namespace WRMY.Lobby { }

public class PlayerData
{
    internal int _shopState;
    public int shopState { get { return _shopState; } set { _shopState = value; } }
    public bool nextVisitScheduledByMassage;
}

public class DataManager
{
    public static DataManager instance = new DataManager();
    public PlayerData nowPlayer = new PlayerData();
    public readonly List<int> ScheduledVisits = new List<int>();
    public void ScheduleNextArinVisit(int days) { ScheduledVisits.Add(days); }
}

public class LobbyUIManager { }

public class MapManager
{
    public readonly List<string> Calls = new List<string>();
    public void EnterNightMode() { Calls.Add("EnterNightMode"); }
}

public static class UIText
{
    public static string Get(string key) { return key; }
}
