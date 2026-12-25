package ru.realestate;
import jakarta.persistence.*;import java.time.*;import java.util.*;
@Entity @Table(name="building") public class Building {
 @Id @GeneratedValue(strategy=GenerationType.IDENTITY) Long id;
 @Column(name="name_text",length=200,nullable=false) String nameText;
 @Column(name="address_text",length=200,nullable=false) String address;
 @Column(name="layout_text",length=200,nullable=false) String layout;
 @Column(name="builder",length=200,nullable=false) String builder;
 @Column(name="pub_date",nullable=false) Instant published;
 @Column(nullable=false,columnDefinition="text") String img;
 int price;
 Map<String,Object> view(){return Map.of("id",id,"name_text",nameText,"address_text",address,"layout_text",layout,"builder",builder,"pub_date",published,"img",img,"price",price);}
}
