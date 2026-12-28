---
layout: default
title: Home
---

{% assign zh_posts = site.posts | where: "lang", "zh" %}
{% if zh_posts.size > 0 %}
  {% assign feed_posts = zh_posts %}
{% else %}
  {% assign feed_posts = site.posts %}
{% endif %}
{% assign latest = feed_posts | first %}

<div class="home-page">
  <h1 class="home-title">{{ site.title }}</h1>
  <p class="home-subtitle">{{ site.description }} · 每日北京时间 08:00 自动更新</p>

  {% if latest %}
  <section class="latest-card" aria-label="最新一期">
    <div class="latest-card__eyebrow">最新一期</div>
    <h2 class="latest-card__title">
      <a href="{{ latest.url | relative_url }}">{{ site.title }} {{ latest.date | date: "%Y-%m-%d" }}</a>
    </h2>
    <p class="latest-card__excerpt">
      {% assign plain = latest.content | strip_html | replace: "&#10;", " " | normalize_whitespace %}
      {{ plain | truncate: 130 }}
    </p>
    <a class="latest-card__cta" href="{{ latest.url | relative_url }}">阅读全文 →</a>
  </section>
  {% endif %}

  <section class="recent-section" aria-label="最近更新">
    <div class="section-heading-row">
      <h2>最近更新</h2>
      <a class="rss-pill" href="{{ '/feed-zh.xml' | relative_url }}" aria-label="订阅 RSS">{% include rss-icon.html %} <span>RSS</span></a>
    </div>

    <ul class="archive-list">
      {% for post in feed_posts limit: 10 %}
      <li>
        <a href="{{ post.url | relative_url }}">
          <span class="archive-item__title">{{ site.title }} {{ post.date | date: "%Y-%m-%d" }}</span>
          <span class="archive-item__date">{{ post.date | date: "%Y-%m-%d" }}</span>
        </a>
      </li>
      {% else %}
      <li class="archive-empty">暂无已发布的日报</li>
      {% endfor %}
    </ul>

    <p class="archive-more">
      <a href="{{ '/archive/' | relative_url }}">查看全部归档 →</a>
    </p>
  </section>
</div>
