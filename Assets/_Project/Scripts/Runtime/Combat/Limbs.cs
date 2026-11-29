using System;
using Alcax.Characters;
using UnityEngine;
using UnityEngine.AI;

namespace Alcax.Combat
{
    public enum Limb { None, Head, Torso, LeftArm, RightArm, LeftLeg, RightLeg }

    /// <summary>
    /// Per-limb health for a person (alongside Health, which still decides life and death). A hit lands on a limb by
    /// the hit collider it struck (HB_Head, HB_UpperArmL, HB_ShinR...); enough damage to one limb cripples it:
    ///   - a leg: they limp and can't run (about 1.2 m/s at best); both legs: down on the spot (they can still shoot);
    ///   - an arm: a crippled gun arm (right) wrecks their aim, the other arm spoils it; free arms hang dead;
    ///   - the head: a daze for several seconds (staggering, swaying, aim all over).
    /// Effects reach the body through HumanMotor (limp, hanging arm, daze, downed) and the mind through SpeedCap and
    /// AimScale (Operative reads them); speed is also capped on the agent directly so every walker obeys it.
    /// Runs late (after the minds have set their speeds).
    /// </summary>
    [DefaultExecutionOrder(500)]
    public class Limbs : MonoBehaviour
    {
        [Tooltip("Each limb's health as a share of the person's max health")]
        [SerializeField] float headShare = 0.5f, armShare = 0.35f, legShare = 0.45f;
        [SerializeField] float dazeSeconds = 7f;

        readonly float[] hp = new float[7], max = new float[7];
        readonly bool[] crippled = new bool[7];
        Health health;
        HumanMotor motor;
        NavMeshAgent agent;
        float dazedUntil = -1f;

        /// <summary>A limb was crippled.</summary>
        public event Action<Limb> Crippled;

        public bool IsCrippled(Limb l) => crippled[(int)l];
        public int LegsCrippled => (crippled[(int)Limb.LeftLeg] ? 1 : 0) + (crippled[(int)Limb.RightLeg] ? 1 : 0);
        public bool Downed => LegsCrippled == 2;
        public bool Dazed => Time.time < dazedUntil;
        public float DazeAmount => Mathf.Clamp01((dazedUntil - Time.time) / 2.5f);
        /// <summary>Fastest they can move (m/s): no limit, a limp, or none at all.</summary>
        public float SpeedCap => Downed ? 0f : LegsCrippled == 1 ? 1.2f : Dazed ? 2.2f : float.MaxValue;
        public bool CanRun => LegsCrippled == 0 && !Dazed;
        /// <summary>Aim error multiplier.</summary>
        public float AimScale => (crippled[(int)Limb.RightArm] ? 2.4f : 1f) * (crippled[(int)Limb.LeftArm] ? 1.5f : 1f) * (Dazed ? 1f + 2f * DazeAmount : 1f) * (Downed ? 1.2f : 1f);
        /// <summary>The limb's health left, 0..1.</summary>
        public float Fraction(Limb l) => max[(int)l] > 0f ? hp[(int)l] / max[(int)l] : 1f;

        void Awake()
        {
            health = GetComponent<Health>();
            motor = GetComponent<HumanMotor>();
            agent = GetComponent<NavMeshAgent>();
        }

        void Start()
        {
            if (health == null) { enabled = false; return; }
            float m = health.Max;
            max[(int)Limb.Head] = m * headShare;
            max[(int)Limb.LeftArm] = max[(int)Limb.RightArm] = m * armShare;
            max[(int)Limb.LeftLeg] = max[(int)Limb.RightLeg] = m * legShare;
            for (int i = 0; i < 7; i++) hp[i] = max[i];
            health.Damaged += OnDamaged;
        }

        void OnDestroy() { if (health != null) health.Damaged -= OnDamaged; }

        /// <summary>Which limb a hit collider belongs to (by the hit collider names CharacterRig gives the bones).</summary>
        public static Limb Of(Collider c)
        {
            if (c == null) return Limb.None;
            var n = c.name;
            if (n.Contains("Head") || n.Contains("Neck")) return Limb.Head;
            bool left = n.EndsWith("L"), right = n.EndsWith("R");
            if (n.Contains("Arm") || n.Contains("Hand")) return left ? Limb.LeftArm : right ? Limb.RightArm : Limb.None;
            if (n.Contains("Thigh") || n.Contains("Shin") || n.Contains("Foot") || n.Contains("Leg")) return left ? Limb.LeftLeg : right ? Limb.RightLeg : Limb.None;
            if (n.Contains("Torso") || n.Contains("Hips") || n.Contains("Chest") || n.Contains("Spine")) return Limb.Torso;
            return Limb.None;
        }

        void OnDamaged(DamageInfo info)
        {
            var l = Of(info.Collider);
            if (l == Limb.None || l == Limb.Torso) return;
            int i = (int)l;
            hp[i] = Mathf.Max(0f, hp[i] - info.Amount);
            if (l == Limb.Head) dazedUntil = Mathf.Max(dazedUntil, Time.time + Mathf.Clamp(info.Amount / 30f, 0.4f, 1.5f));   // (any knock to the head rattles)
            if (hp[i] <= 0f && !crippled[i] && !health.IsDead) Cripple(l);
        }

        public void Cripple(Limb l)
        {
            int i = (int)l;
            if (crippled[i]) return;
            crippled[i] = true;
            hp[i] = 0f;
            if (l == Limb.Head) dazedUntil = Time.time + dazeSeconds;
            Crippled?.Invoke(l);
        }

        void Update()
        {
            if (health == null || health.IsDead) return;
            if (agent != null && agent.enabled && agent.speed > SpeedCap) agent.speed = SpeedCap;
            if (motor == null) return;
            motor.LimpLeft = crippled[(int)Limb.LeftLeg] && !Downed ? 1f : 0f;
            motor.LimpRight = crippled[(int)Limb.RightLeg] && !Downed ? 1f : 0f;
            motor.HangLeftArm = crippled[(int)Limb.LeftArm];
            motor.HangRightArm = crippled[(int)Limb.RightArm];
            motor.Daze = DazeAmount;
            motor.Downed = Downed;
        }
    }
}
