using UnityEngine;

namespace Alcax.Ambient
{
    /// <summary>
    /// A fixture hanging from a ceiling point (a pendant on its cable): a pendulum. The object's origin is the
    /// ceiling point; a rigidbody jointed there swings under gravity, and anything that hits its collider (a shot,
    /// a thrown object, a body) pushes it. A swing dies down in a few seconds (air, and the cable's stiffness near rest), and it comes to rest hanging straight.
    /// Its light (a child) swings with it, so it must not be baked (Mixed: direct moves, the bounce stays baked).
    /// </summary>
    [RequireComponent(typeof(Rigidbody))]
    public class HangingFixture : MonoBehaviour
    {
        [SerializeField] float mass = 3.5f;          // a glass and metal shade on its cable
        [SerializeField] float swingLimit = 75f;      // how far it can swing from straight down (deg)
        [SerializeField] float swingDamping = 0.9f;     // linear damping on the shade: a big swing dies down in about five seconds
        [Tooltip("Extra damping as it nears rest (the cable's own stiffness), so it stops instead of creeping.")]
        [SerializeField] float settleDamping = 3f;

        Rigidbody body;
        [Tooltip("Collider around the shade: centre below the ceiling point (m) and radius")]
        [SerializeField] float shadeDepth = 1.64f, shadeRadius = 0.14f, shadeHeight = 0.22f;

        void Awake()
        {
            var rb = body = GetComponent<Rigidbody>();
            rb.mass = mass;
            // The swing is the shade moving around the pivot (its centre of mass is the shade): linear damping slows
            // it; angular damping acts about the shade itself and only calms its spin
            rb.linearDamping = swingDamping;
            rb.angularDamping = 1f;
            rb.interpolation = RigidbodyInterpolation.Interpolate;
            rb.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
            rb.centerOfMass = Vector3.down * shadeDepth;   // (the weight is the shade, at the end of the cable)
            rb.maxAngularVelocity = 30f;

            if (GetComponent<CapsuleCollider>() == null)
            {
                var c = gameObject.AddComponent<CapsuleCollider>();
                c.direction = 1; c.center = Vector3.down * shadeDepth; c.radius = shadeRadius; c.height = Mathf.Max(shadeHeight, shadeRadius * 2f);
            }

            // Pinned at the ceiling point: free to swing, no stretching, a limit so it never loops over
            var j = gameObject.AddComponent<ConfigurableJoint>();
            j.autoConfigureConnectedAnchor = false;
            j.anchor = Vector3.zero;
            j.connectedAnchor = transform.position;   // (connected to the world)
            j.xMotion = j.yMotion = j.zMotion = ConfigurableJointMotion.Locked;
            j.angularXMotion = ConfigurableJointMotion.Limited;
            j.angularZMotion = ConfigurableJointMotion.Limited;
            j.angularYMotion = ConfigurableJointMotion.Limited;   // (a little twist on its cable)
            j.lowAngularXLimit = new SoftJointLimit { limit = -swingLimit };
            j.highAngularXLimit = new SoftJointLimit { limit = swingLimit };
            j.angularZLimit = new SoftJointLimit { limit = swingLimit };
            j.angularYLimit = new SoftJointLimit { limit = 25f };
            j.projectionMode = JointProjectionMode.PositionAndRotation;
        }

        void FixedUpdate()
        {
            if (body.IsSleeping()) return;
            // Near rest the swing is small and slow: bleed it off harder so the shade stops dead
            float v = body.linearVelocity.magnitude;
            if (v < 0.5f) body.linearVelocity *= 1f / (1f + settleDamping * (1f - v / 0.5f) * Time.fixedDeltaTime);
        }
    }
}
