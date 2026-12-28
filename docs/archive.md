---
layout: default
title: 归档
permalink: /archive/
---

{% assign zh_posts = site.posts | where: "lang", "zh" %}
{% if zh_posts.size > 0 %}
  {% assign archive_posts = zh_posts %}
{% else %}
  {% assign archive_posts = site.posts %}
{% endif %}

<div class="archive-page">
  <h1 class="page-heading">归档</h1>

  {% assign current_month = "" %}
  {% for post in archive_posts %}
    {% assign month = post.date | date: "%Y 年 %m 月" %}
    {% if month != current_month %}
      {% unless forloop.first %}</ul>{% endunless %}
      <h2 class="archive-month">{{ month }}</h2>
      <ul class="archive-list">
      {% assign current_month = month %}
    {% endif %}
    <li>
      <a href="{{ post.url | relative_url }}">
        <span class="archive-item__title">{{ site.title }} {{ post.date | date: "%Y-%m-%d" }}</span>
        <span class="archive-item__date">{{ post.date | date: "%Y-%m-%d" }}</span>
      </a>
    </li>
    {% if forloop.last %}</ul>{% endif %}
  {% else %}
    <p class="archive-empty">暂无已发布的日报</p>
  {% endfor %}
</div>
