export interface ComparisonRow {
  cells: string[]
  exampleFr?: string
}

export interface ComparisonSheet {
  id: string
  title: string
  shortTitle: string
  level: string
  summary: string
  columns: string[]
  rows: ComparisonRow[]
  traps: string[]
}

export const COMPARISON_SHEETS: ComparisonSheet[] = [
  {
    id: 'past-tenses',
    title: 'Passé composé · Imparfait · Plus-que-parfait',
    shortTitle: 'Các thì quá khứ',
    level: 'B1',
    summary: 'Phân biệt hành động hoàn tất, bối cảnh kéo dài và hành động xảy ra trước một mốc quá khứ.',
    columns: ['Thì', 'Dùng khi nào', 'Dấu hiệu hay gặp'],
    rows: [
      {
        cells: [
          'Passé composé',
          'Hành động xảy ra 1 lần, đã kết thúc, làm tiến trình câu chuyện đi tiếp.',
          'hier, soudain, tout à coup, une fois, pendant 2 heures',
        ],
        exampleFr: 'Hier, il a plu toute la matinée puis je suis sorti.',
      },
      {
        cells: [
          'Imparfait',
          'Bối cảnh, miêu tả, thói quen lặp lại, trạng thái đang diễn ra khi việc khác xen vào.',
          'd’habitude, chaque été, autrefois, pendant que, tandis que',
        ],
        exampleFr: 'Quand j’étais petit, nous allions à la mer chaque été.',
      },
      {
        cells: [
          'Plus-que-parfait',
          'Hành động hoàn tất TRƯỚC một hành động khác trong quá khứ.',
          'déjà, avant que, dès que (trong mạch quá khứ)',
        ],
        exampleFr: 'Quand je suis arrivé, le train était déjà parti.',
      },
    ],
    traps: [
      'Với động từ trạng thái (être, avoir, savoir, vouloir, pouvoir) khi mô tả bối cảnh thường dùng imparfait.',
      'Trong câu diễn tả việc đang làm thì có việc khác xen vào: việc đang làm = imparfait, việc xen vào = passé composé.',
    ],
  },
  {
    id: 'subjonctif-vs-indicatif',
    title: 'Subjonctif vs Indicatif',
    shortTitle: 'Subjonctif vs Indicatif',
    level: 'B2',
    summary: 'Chìa khóa nằm ở từ/liên từ kích hoạt trước mệnh đề « que »: chắc chắn → indicatif, cảm xúc/ý muốn/nhượng bộ → subjonctif.',
    columns: ['Nhóm nghĩa', 'Dùng Subjonctif', 'Dùng Indicatif'],
    rows: [
      {
        cells: [
          'Quan điểm / nhận thức',
          'douter que, ne pas penser que, il n’est pas sûr que',
          'penser que, croire que, savoir que, être sûr que',
        ],
        exampleFr: 'Je pense qu’il a raison, mais je doute qu’il vienne.',
      },
      {
        cells: [
          'Ý muốn / cần thiết / cảm xúc',
          'il faut que, vouloir que, souhaiter que, être content que',
          'espérer que (dùng futur / présent!)',
        ],
        exampleFr: 'J’espère que tu réussiras. / Il faut que tu réussisses.',
      },
      {
        cells: [
          'Liên từ thời gian',
          'avant que, jusqu’à ce que, en attendant que',
          'après que, dès que, pendant que, lorsque',
        ],
        exampleFr: 'Téléphone-moi avant qu’il parte / après qu’il est parti.',
      },
      {
        cells: [
          'Nhượng bộ / mục đích',
          'bien que, quoique, pour que, afin que, à moins que',
          'parce que, puisque, alors que, même si',
        ],
        exampleFr: 'Bien qu’il soit fatigué, il continue. / Même s’il est fatigué…',
      },
    ],
    traps: [
      '« bien que » + subjonctif, nhưng « même si » + indicatif (rất hay bẫy ở TCF).',
      '« espérer que » luôn đi với indicatif, không dùng subjonctif.',
      '« après que » về ngữ pháp chuẩn đi với indicatif (après qu’il est arrivé).',
    ],
  },
  {
    id: 'relative-pronouns',
    title: 'Đại từ quan hệ: qui · que · dont · où · lequel',
    shortTitle: 'Đại từ quan hệ',
    level: 'B1',
    summary: 'Chọn đại từ dựa vào chức năng ngữ pháp của nó trong mệnh đề sau (chủ ngữ, tân ngữ, cụm có de, nơi chốn/thời gian).',
    columns: ['Đại từ', 'Thay cho', 'Mẫu nhận diện'],
    rows: [
      {
        cells: ['qui', 'Chủ ngữ (người hoặc vật)', '___ + động từ chia'],
        exampleFr: 'C’est le collègue qui parle bien espagnol.',
      },
      {
        cells: ['que / qu’', 'Tân ngữ trực tiếp (COD)', '___ + chủ ngữ + động từ'],
        exampleFr: 'Le livre que j’ai acheté est passionnant.',
      },
      {
        cells: ['dont', 'Cụm đi với giới từ « de »', 'parler de, avoir besoin de, être fier de, sở hữu'],
        exampleFr: 'Voici le projet dont je t’ai parlé hier.',
      },
      {
        cells: ['où', 'Nơi chốn hoặc thời gian', 'thay cho dans/à/en + danh từ, hoặc ngày/năm'],
        exampleFr: 'Le jour où je l’ai rencontré, il neigeait.',
      },
      {
        cells: ['lequel / laquelle / lesquels', 'Vật đi sau giới từ (trừ de)', 'avec lequel, dans laquelle, sur lesquels…'],
        exampleFr: 'C’est la raison pour laquelle je refuse.',
      },
    ],
    traps: [
      '« de + lequel » rút gọn thành duquel / de laquelle / desquels (ví dụ: à côté duquel).',
      '« à + lequel » rút gọn thành auquel / à laquelle / auxquels (ví dụ: le concours auquel il participe).',
      'Nếu sau chỗ trống là một câu đầy đủ và động từ cần « de », chọn « dont » chứ không chọn « que ».',
    ],
  },
  {
    id: 'object-pronouns-order',
    title: 'Thứ tự đại từ bổ ngữ (COD · COI · y · en)',
    shortTitle: 'Thứ tự đại từ',
    level: 'B2',
    summary: 'Nhớ quy tắc xếp hàng trước động từ (hoặc trước nguyên thể nếu có động từ bán trợ động).',
    columns: ['Vị trí', 'Đại từ', 'Thay cho'],
    rows: [
      {
        cells: ['1', 'me / te / se / nous / vous', 'Tân ngữ ngôi 1, 2 và phản thân'],
      },
      {
        cells: ['2', 'le / la / l’ / les', 'COD (người/vật xác định)'],
      },
      {
        cells: ['3', 'lui / leur', 'COI (à + người)'],
      },
      {
        cells: ['4', 'y', 'Nơi chốn hoặc à + vật/ý tưởng'],
      },
      {
        cells: ['5', 'en', 'Số lượng, de + danh từ/vật/ý tưởng'],
        exampleFr: 'Je lui en parle. / Il me le prête. / Nous nous y habituons.',
      },
    ],
    traps: [
      'Trong thể mệnh lệnh khẳng định, đại từ đứng SAU động từ và đổi me/te thành moi/toi (Donne-le-moi !), nhưng với y/en dùng m’en/t’en (Parles-en !).',
      'Với passé composé, đại từ luôn đứng TRƯỚC trợ động từ avoir/être (Je les ai vus — nhớ hợp giống số với COD đứng trước).',
    ],
  },
  {
    id: 'connectors-b1-b2',
    title: 'Từ nối lập luận B1–B2',
    shortTitle: 'Từ nối lập luận',
    level: 'B2',
    summary: 'Phân loại theo ý nghĩa và đặc biệt chú ý cấu trúc đi sau (+ danh từ hay + mệnh đề).',
    columns: ['Chức năng', '+ Mệnh đề (S + V)', '+ Danh từ / Nguyên thể'],
    rows: [
      {
        cells: [
          'Nhượng bộ / đối lập',
          'pourtant, cependant, néanmoins, en revanche, bien que (+ subj.)',
          'malgré, en dépit de (+ N)',
        ],
        exampleFr: 'Malgré la pluie, ils sont sortis. / Il pleut ; pourtant, ils sortent.',
      },
      {
        cells: [
          'Nguyên nhân',
          'parce que, puisque, comme, étant donné que',
          'grâce à (tích cực), à cause de (tiêu cực), en raison de',
        ],
        exampleFr: 'Grâce à ton aide, j’ai fini à temps.',
      },
      {
        cells: [
          'Hệ quả',
          'donc, par conséquent, c’est pourquoi, ainsi, si bien que',
          'd’où (+ N)',
        ],
        exampleFr: 'Il a beaucoup neigé, si bien que les routes sont fermées.',
      },
      {
        cells: [
          'Mục đích',
          'pour que (+ subj.), afin que (+ subj.)',
          'pour, afin de, dans le but de (+ inf.)',
        ],
        exampleFr: 'Je révise tous les jours afin de réussir le TCF.',
      },
    ],
    traps: [
      'Không viết « malgré que » trong văn chuẩn — dùng « malgré + danh từ » hoặc « bien que + subjonctif ».',
      '« grâce à » chỉ dùng cho kết quả tốt; kết quả xấu phải dùng « à cause de ».',
    ],
  },
  {
    id: 'verb-prepositions',
    title: 'Giới từ đi với động từ dễ nhầm (à vs de)',
    shortTitle: 'Giới từ à / de',
    level: 'B1',
    summary: 'Một số động từ đổi nghĩa hoàn toàn hoặc bắt buộc đúng giới từ « à » / « de » trước danh từ hay động từ nguyên thể.',
    columns: ['Động từ + à', 'Động từ + de', 'Ghi chú đổi nghĩa'],
    rows: [
      {
        cells: [
          'réussir à + inf.',
          'essayer de / décider de + inf.',
          'réussir à (làm được), décider de (quyết định)',
        ],
        exampleFr: 'Elle a décidé de partir et a réussi à trouver un emploi.',
      },
      {
        cells: [
          's’intéresser à, s’habituer à',
          'avoir besoin de, se souvenir de, se passer de',
          'nhớ dùng « y » với nhóm à, dùng « en » với nhóm de',
        ],
        exampleFr: 'Tu t’intéresses à ce poste ? Oui, je m’y intéresse.',
      },
      {
        cells: [
          'penser à (nghĩ tới ai/gì)',
          'penser de (nêu ý kiến về)',
          'Qu’est-ce que tu en penses ? vs J’y pense.',
        ],
        exampleFr: 'Je pense souvent à mes vacances. / Que penses-tu de ce film ?',
      },
      {
        cells: [
          'manquer à (ai đó thấy nhớ)',
          'manquer de (thiếu cái gì)',
          'Tu me manques. / Nous manquons de temps.',
        ],
        exampleFr: 'Ce projet manque de budget.',
      },
      {
        cells: [
          'servir à (dùng để làm gì)',
          'se servir de (sử dụng cái gì)',
          'À quoi ça sert ? / Je me sers de ce dictionnaire.',
        ],
      },
    ],
    traps: [
      '« empêcher quelqu’un de faire », « permettre à quelqu’un de faire », « demander à quelqu’un de faire » — đừng nhầm vị trí à và de.',
      '« téléphoner à », « obéir à », « répondre à » đi với à (nên thay bằng lui/leur, không dùng le/la/les).',
    ],
  },
]
