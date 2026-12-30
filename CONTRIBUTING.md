# 贡献指南 / Contributing

欢迎提名新账号，或指出名单里已经变水的账号。请用 Pull Request 或 Issue。

## 提名新账号

开一个 Issue，或直接改 `data/accounts.json` 并同步 `data/accounts.csv`，提交 PR。请写清：

1. 账号 handle，以及它属于哪一类：`solo_founders`、`ai_builders`、`chinese_builders`。
2. 一条该账号自己发的原创帖链接，发布时间须在提名日前 30 天内。
3. 一句话说明这条帖子具体提供了什么：真实收入或成本、亲手实测、可复用的做法，或拆穿一个常见说法。
4. 如果时间线里夹着生活帖、旅行帖或社群推广，请写进 `caveat`，不要省略。

不收录：

- 以生活炫耀、情绪搬运、官宣稿或资源收藏帖为主的账号。
- 主要靠回复、转推刷存在感，原创干货很少的账号。
- 只有粉丝数、蓝 V 或名气，拿不出近 30 天原创样本的账号。

## 指出该移出的账号

开一个 Issue，附上 handle 和原因，例如：

- 超过 30 天没有原创高信号帖。
- 近期内容明显转向生活炫耀、软广、官宣或重复搬运。
- 样本帖已删除，或链接对不上这个账号。

维护时会把这类账号标为 `pruned` 或移出当前名单，并在提交说明里写原因。

## 本地检查

```bash
python3 scripts/validate.py
```

PR 和推送到 `main` 时，GitHub Actions 会跑同一条检查。JSON 和 CSV 必须逐行一致，样本帖必须属于该账号本人，且落在核验日前 30 天内。

---

Nominations and pruning reports are welcome as issues or pull requests. A new account needs one original post from that account, published within the last 30 days, plus one sentence on what the post actually shows. Flag accounts that went quiet or drifted into lifestyle posts, PR, or repost sludge. Run `python3 scripts/validate.py` before opening a pull request.
