export const DEFAULT_MAJOR_PHOTO = 'general'

// Specific titles take precedence when they are more informative than the source category.
const majorPhotos = [
  ['ai', /^(人工智能|智能科学与技术|机器学习|金融.*(?:人工智能|AI))/i],
  ['robotics', /^(自动化|机器人工程|工业机器人|智能机器人|机械电子|智能制造)/],
  ['energy', /^(电气工程|新能源|储能|风力发电|光伏|核工程)/],
  ['economics', /^(经济统计学|数字经济|金融统计|税收学|财政学)/],
  ['finance', /^(金融|精算|投资学|保险学)/],
  ['math', /^(应用统计|统计学|数学|信息与计算科学)/],
  ['business', /^(国际经济与贸易|国际贸易|国际商务|商务经济学)/],
  ['economics', /^(会计|审计|财务管理|经济学)/],
  ['computing', /^(计算机|软件工程|网络工程|网络安全|信息安全|网络空间安全|数据科学与大数据)/],
] as const

const subjectPhotos = [
  ['economics', /经济|财政|财务会计|会计|税务|统计/],
  ['finance', /金融|精算|保险|投资/],
  ['electronics', /电子信息|通信|集成电路|微电子|光电|仪器|半导体/],
  ['energy', /电气|电力|能源|热能|发电|核工程|水电设备/],
  ['computing', /计算机|软件|数据科学|大数据|网络安全|信息技术|信息安全/],
  ['robotics', /自动化|机器人|机电|智能制造/],
  ['aviation', /航空|航天|飞行|无人机/],
  ['architecture', /建筑|规划|土木|土建|建设工程|市政|水利|房地产/],
  ['transport', /物流|交通|运输|铁道|轨道|船舶|邮政|航海/],
  ['mechanical', /机械|汽车|材料|工业工程|制造|力学|轻工|包装|印刷|安全工程|兵器/],
  ['medicine', /医学|医药|医技|药学|药品|护理|康复|视光|卫生|健康|助产/],
  ['biology', /生物/],
  ['chemistry', /化学|化工|制药|轻化工/],
  ['agriculture', /农学|农业|植物|畜牧|林业|林学|水产|渔业|动物|草学|园艺/],
  ['geography', /地理|地质|测绘|环境|海洋|气象|大气|自然保护|地球|水文|矿|煤炭|石油|地球物理|资源勘查/],
  ['math', /数学|物理|天文/],
  ['law', /法学|法律|公安|司法|侦查|安全防范|检察/],
  ['sports', /体育|运动|休闲体育/],
  ['food', /食品|餐饮|烹饪|粮食/],
  ['tourism', /旅游|酒店|会展/],
  ['music', /音乐|舞蹈|表演艺术/],
  ['media', /新闻|传播|影视|戏剧|播音|广播|媒体|摄影/],
  ['art', /美术|设计学|艺术|书法|绘画|纺织服装|雕塑|服装/],
  ['education', /教育|心理|师范/],
  ['business', /管理|贸易|商贸|电子商务|市场营销|公共服务|公共事业|文秘/],
  ['humanities', /语言|文学|历史|哲学|政治|社会学|马克思主义|民族|文化|档案/],
] as const

export function majorPhoto(name: unknown, group: unknown): string {
  const title = String(name ?? '').trim()
  const category = String(group ?? '')
  return majorPhotos.find(([, pattern]) => pattern.test(title))?.[0]
    ?? subjectPhotos.find(([, pattern]) => pattern.test(category))?.[0]
    ?? subjectPhotos.find(([, pattern]) => pattern.test(title))?.[0]
    ?? DEFAULT_MAJOR_PHOTO
}
