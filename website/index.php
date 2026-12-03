<?php
require_once __DIR__ . '/../includes/bootstrap.php';

$pageTitle = 'Home - Etown Robotic Delivery Systems';
include __DIR__ . '/Classes/header.php';

// Media files go in website/media/ (the page works without them)
$robotPhoto = 'media/robot.jpeg';
$robotVideo = 'media/robot-demo.mp4';
$hasPhoto   = file_exists(__DIR__ . '/' . $robotPhoto);
$hasVideo   = file_exists(__DIR__ . '/' . $robotVideo);
?>

<link rel="stylesheet" href="/website/Styles/home.css?v=1">

<div class="home">

    <!-- Hero -->
    <section class="hero">
        <div>
            <span class="hero-eyebrow">Elizabethtown College</span>
            <h1>Delivery, handled by a robot.</h1>
            <p>
                Order an item from this website and our autonomous robot will
                pick it up and bring it to you. Track every order from request
                to delivery.
            </p>
            <div class="hero-buttons">
                <a href="/website/order.php" class="btn btn-solid">Place an Order</a>
                <?php if (isLoggedIn()): ?>
                    <a href="/website/profile.php" class="btn btn-outline">My Profile</a>
                <?php else: ?>
                    <a href="/website/register.php" class="btn btn-outline">Create an Account</a>
                <?php endif; ?>
            </div>
        </div>

        <div>
            <?php if ($hasPhoto): ?>
                <div class="media-frame">
                    <img src="/website/<?= htmlspecialchars($robotPhoto) ?>"
                         alt="The Etown Robotic Delivery System robot">
                </div>
            <?php else: ?>
                <div class="media-placeholder">
                    <span class="icon">🤖</span>
                    Robot photo coming soon
                </div>
            <?php endif; ?>
        </div>
    </section>

    <!-- How it works -->
    <h2 class="section-title">How it works</h2>
    <p class="section-subtitle">From click to doorstep in three steps.</p>

    <section class="steps">
        <div class="step">
            <div class="step-number">1</div>
            <h3>Place your order</h3>
            <p>Log in, choose an item from the list, and submit your request.</p>
        </div>
        <div class="step">
            <div class="step-number">2</div>
            <h3>The robot gets to work</h3>
            <p>The robot checks for new orders, finds your item and heads out to deliver it.</p>
        </div>
        <div class="step">
            <div class="step-number">3</div>
            <h3>Track it live</h3>
            <p>Your order status updates automatically once the robot finishes the delivery.</p>
        </div>
    </section>

    <!-- Video -->
    <section class="video-section">
        <h2 class="section-title">See it in action</h2>
        <p class="section-subtitle">Watch the robot complete a delivery.</p>

        <?php if ($hasVideo): ?>
            <div class="media-frame">
                <video controls preload="metadata"
                       <?= $hasPhoto ? 'poster="/website/' . htmlspecialchars($robotPhoto) . '"' : '' ?>>
                    <source src="/website/<?= htmlspecialchars($robotVideo) ?>" type="video/mp4">
                    Your browser does not support video playback.
                </video>
            </div>
        <?php else: ?>
            <div class="media-placeholder">
                <span class="icon">🎬</span>
                Demo video coming soon
            </div>
        <?php endif; ?>
    </section>

</div>

<?php include __DIR__ . '/Classes/footer.php'; ?>