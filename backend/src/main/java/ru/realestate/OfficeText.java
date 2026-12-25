package ru.realestate;
import org.springframework.stereotype.Component;import java.time.*;import java.time.format.DateTimeFormatter;import java.util.*;import java.text.NumberFormat;
@Component("officeText") public class OfficeText {
 public String price(Number n){return n==null?"—":NumberFormat.getIntegerInstance(Locale.forLanguageTag("ru-RU")).format(n)+" ₽";}
 public String time(Object v){if(v==null)return "Не указано";String s=v.toString().replace('T',' ');try{var d=LocalDateTime.parse(s.substring(0,16).replace(' ','T'));return d.format(DateTimeFormatter.ofPattern("dd.MM.yyyy · HH:mm"));}catch(Exception e){return s;}}
 public String status(String s){return switch(s==null?"":s){case "SENT"->"Отправлено";case "FAILED"->"Ошибка";case "UNCERTAIN"->"Проверить";case "PROCESSING"->"Отправляется";case "RETRY"->"Повтор";case "PENDING"->"В очереди";default->"Без отправки";};}
 public String source(String s){return switch(s==null?"":s){case "MANUAL"->"Сотрудник";case "GENERAL"->"Общая форма";case "BUILDING"->"Карточка ЖК";default->"Архив";};}
 public String role(String s){return switch(s==null?"":s){case "OWNER"->"Владелец";case "EDITOR"->"Редактор";case "MANAGER"->"Менеджер";default->"Без роли";};}
 public String roles(String s){return s==null||s.isBlank()?"Нет прямых ролей":String.join(", ",Arrays.stream(s.split(",")).map(String::strip).map(this::role).toList());}
 public String action(String s){return switch(s){case "CHANGE_SELF_PASSWORD"->"Изменён собственный пароль";case "ADD_LEAD"->"Добавлено обращение";case "DELETE_LEAD"->"Удалено обращение";case "SAVE_BUILDING"->"Сохранён жилой комплекс";case "DELETE_BUILDING"->"Удалён жилой комплекс";case "CHILD_layout"->"Изменены планировки";case "CHILD_building_image"->"Изменена галерея";case "CHILD_building_description"->"Изменено описание";case "SAVE_ACCOUNT"->"Сохранена учётная запись";case "SAVE_GROUP"->"Сохранена группа";case "DELETE_GROUP"->"Удалена группа";case "DELETE_DISABLED_ACCOUNT"->"Удалена заблокированная запись";case "RETRY_NOTIFICATION"->"Повторена отправка";case "UPDATE_LEAD"->"Изменено обращение";default->s;};}
}
