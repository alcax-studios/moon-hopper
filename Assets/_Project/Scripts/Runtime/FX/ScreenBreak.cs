using System.Collections;
using System.Collections.Generic;
using Alcax.Audio;
using Alcax.Combat;
using UnityEngine;

namespace Alcax.FX
{
    /// <summary>
    /// A screen that breaks when shot or struck (the TV): the first hit kills the picture (it goes black, a burst of
    /// sparks and a crack of glass, a few dying sparks after), and every hit leaves its own crack where it landed.
    /// </summary>
    public class ScreenBreak : MonoBehaviour, IShotTarget
    {
        [Tooltip("The screen's material slot (name contains this)")]
        [SerializeField] string screenMaterial = "Screen";

        bool dead;
        readonly List<Transform> cracks = new List<Transform>();
        static Material deadScreen;

        public void OnShot(Vector3 point, Vector3 normal, Vector3 dir, float damage)
        {
            if (!dead) Kill(point, normal);
            Crack(point, normal);
        }

        void Kill(Vector3 point, Vector3 normal)
        {
            dead = true;
            var black = DeadScreen();
            foreach (var r in GetComponentsInChildren<MeshRenderer>())
            {
                var m = r.sharedMaterials;
                bool changed = false;
                for (int i = 0; i < m.Length; i++) if (m[i] != null && m[i].name.Contains(screenMaterial)) { m[i] = black; changed = true; }
                if (changed) r.sharedMaterials = m;
            }
            foreach (var l in GetComponentsInChildren<Light>()) l.enabled = false;
            FXManager.Sparks(point, normal, 14);
            SoundManager.PlayAt(Sfx.GlassBreak, point, 0.45f, 0.2f);
            StartCoroutine(Dying(point, normal));
        }

        IEnumerator Dying(Vector3 point, Vector3 normal)
        {
            // A few more sparks as it dies
            for (int i = 0; i < 4; i++)
            {
                yield return new WaitForSeconds(Random.Range(0.3f, 1.4f));
                FXManager.Sparks(point + Random.insideUnitSphere * 0.08f, normal, Random.Range(3, 8));
            }
        }

        void Crack(Vector3 point, Vector3 normal)
        {
            if (cracks.Count > 24) return;
            var n = normal.sqrMagnitude > 0.01f ? normal.normalized : -transform.forward;
            var q = GameObject.CreatePrimitive(PrimitiveType.Quad);
            Destroy(q.GetComponent<Collider>());
            q.name = "ScreenCrack";
            q.transform.position = point + n * 0.003f;
            q.transform.rotation = Quaternion.LookRotation(-n) * Quaternion.Euler(0f, 0f, Random.Range(0f, 360f));
            q.transform.localScale = Vector3.one * Random.Range(0.16f, 0.26f);
            q.transform.SetParent(transform, true);
            q.GetComponent<MeshRenderer>().sharedMaterial = GlassPane.CrackMaterialShared;
            cracks.Add(q.transform);
        }

        static Material DeadScreen()
        {
            if (deadScreen != null) return deadScreen;
            deadScreen = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = "DeadScreen" };
            deadScreen.SetColor("_BaseColor", new Color(0.015f, 0.016f, 0.018f));
            deadScreen.SetFloat("_Smoothness", 0.9f);
            return deadScreen;
        }
    }
}
