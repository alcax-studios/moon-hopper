using System;
using UnityEngine;

namespace Alcax.Combat
{
    public struct DamageInfo
    {
        public float Amount;
        public Vector3 Point;
        public Vector3 Direction;
        public float Knockback;
        public bool Headshot;
        public GameObject Source;
        /// <summary>The collider the hit landed on (a body part's hit collider), when known.</summary>
        public Collider Collider;
    }

    /// <summary>A hit that landed on someone: what it did (for blood, wounds, and severing).</summary>
    public struct HitReport
    {
        public Health Target;
        public DamageInfo Info;
        public bool Killed;    // this hit killed them
        public bool Corpse;    // they were already dead (a body being shot)
    }

    /// <summary>Hit points for anything that can be hurt (the player and zombies).</summary>
    public class Health : MonoBehaviour
    {
        [SerializeField] float maxHealth = 100f;

        public float Max => maxHealth;
        public float Current { get; private set; }
        public float Normalized => maxHealth > 0f ? Current / maxHealth : 0f;
        public bool IsDead { get; private set; }
        /// <summary>The last hit taken (the killing blow, once dead: it decides how the body is thrown).</summary>
        public DamageInfo LastHit { get; private set; }

        public event Action<DamageInfo> Damaged;
        public event Action Died;
        public event Action<float> Healed;

        /// <summary>Every hit on anyone, after its damage (and death) is applied; corpses report through HitCorpse.</summary>
        public static event Action<HitReport> AnyHit;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void ResetStatics() => AnyHit = null;

        /// <summary>A hit on a body that's already dead: no damage, but it bleeds and can come apart.</summary>
        public void HitCorpse(DamageInfo info)
        {
            if (!IsDead) { TakeDamage(info); return; }
            AnyHit?.Invoke(new HitReport { Target = this, Info = info, Corpse = true });
        }

        /// <summary>When this returns true, incoming damage is ignored (admin god mode).</summary>
        public Func<bool> DamageBlocked;
        /// <summary>Scales incoming damage (armor). Null = 1.</summary>
        public Func<DamageInfo, float> DamageScale;

        void Awake()
        {
            Current = maxHealth;
        }

        public void SetMax(float value, bool refill = true)
        {
            maxHealth = Mathf.Max(1f, value);
            if (refill) Current = maxHealth;
        }

        public void TakeDamage(DamageInfo info)
        {
            if (IsDead || info.Amount <= 0f) return;
            if (DamageBlocked != null && DamageBlocked()) return;
            if (DamageScale != null) info.Amount *= Mathf.Max(0f, DamageScale(info));
            Current = Mathf.Max(0f, Current - info.Amount);
            LastHit = info;
            Damaged?.Invoke(info);
            bool killed = false;
            if (Current <= 0f)
            {
                IsDead = true;
                killed = true;
                Died?.Invoke();
            }
            AnyHit?.Invoke(new HitReport { Target = this, Info = info, Killed = killed });
        }

        /// <summary>Bring a dead Health back to full (practice targets).</summary>
        public void Revive()
        {
            IsDead = false;
            Current = maxHealth;
        }

        public bool Heal(float amount)
        {
            if (IsDead || Current >= maxHealth) return false;
            Current = Mathf.Min(maxHealth, Current + amount);
            Healed?.Invoke(amount);
            return true;
        }
    }
}
